"""Native delivery from a saved, reviewed Genesis reconstruction."""

import json
from hashlib import sha256
from copy import deepcopy
from pathlib import Path
from shutil import copyfile
from tempfile import mkdtemp
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import trimesh

from aethryx_anatomy import export_studio_reconstruction, reconstruct_data
from aethryx_avatar import adaptive_retopologize_mesh
from aethryx_bridge import inspect_avatar_glb
from aethryx_materials import bake_reference_basecolor, pbr_map_images
from aethryx_modular import BODY, ModularAvatar
from aethryx_neural_review import require_neural_review
from aethryx_rig import export_rigged_avatar
from studio_project import load_project, save_project, validate_finite_json


def package_for_unity(avatar, output, *, hair_chains=None):
    audit = inspect_avatar_glb(avatar)
    if audit.get("research_only"):
        raise ValueError("El rig experimental carece de aprobación para preparar una entrega.")
    if not audit["valid_native_glb"]:
        raise ValueError("El paquete requiere un GLB articulado válido.")
    from aethryx_runtime import find_resource, find_unity_package
    package = find_unity_package()
    license_file = find_resource("LICENSE")
    audit_fields = ("joints", "visemes", "skinned_nodes", "triangles", "skinned_material_slots",
                    "pc_geometry_targets")
    manifest = {
        "schema": 1, "avatar": "Assets/AETHRYX/avatar.glb",
        "dependencies": {"unity_reference": "2022.3.22f1", "vrchat_sdk_avatars_reference": "3.10.6",
                         "optional_unity_fbx_exporter_reference": "4.2.1"},
        "included": ["GLB with embedded materials", "AETHRYX importer", "installation instructions"],
        "sdk_validated": False,
        "audit": {key: audit[key] for key in audit_fields},
        "recommended_pc_avatar": "Assets/AETHRYX/avatar.glb" if all(audit["pc_geometry_targets"].values()) else None,
    }
    if hair_chains:
        chains_audit = inspect_avatar_glb(hair_chains)
        if chains_audit.get("research_only"):
            raise ValueError("La variante experimental de cadenas requiere aprobación para entrega.")
        if not chains_audit["valid_native_glb"]:
            raise ValueError("La variante de cadenas capilares no pasó la auditoría GLB.")
        manifest["hair_chain_variant"] = "Assets/AETHRYX/avatar-cadenas.glb"
        manifest["hair_chain_audit"] = {key: chains_audit[key] for key in audit_fields}
        if all(chains_audit["pc_geometry_targets"].values()):
            manifest["recommended_pc_avatar"] = manifest["hair_chain_variant"]
    recommended = manifest["recommended_pc_avatar"] or manifest["avatar"]
    instructions = (
        "Abre un proyecto autorizado de Avatars en Unity mediante VRChat Creator Companion.\n"
        "Copia las carpetas Assets y Packages desde este ZIP al proyecto de prueba.\n"
        f"En Tools / AETHRYX / Importar avatar Genesis, selecciona {recommended}.\n"
        "Comprueba los límites locales de geometría en manifest.json y valida con el SDK.\n"
        "Prepara el Avatar Descriptor con Tools / AETHRYX y revisa el resultado con el SDK.\n"
        "Usa Build & Test para la primera prueba. El SDK requiere revisión antes de Build & Publish.\n"
        "La importación crea los activos y el prefab. Si necesitas FBX instala Unity FBX Exporter.\n"
        "Con la variante de cadenas, selecciona la junta inicial de cada mechón y usa Preparar PhysBone.\n"
    )
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        archive.write(avatar, manifest["avatar"])
        if hair_chains:
            archive.write(hair_chains, manifest["hair_chain_variant"])
        for path in sorted(package.rglob("*")):
            if path.is_file():
                archive.write(path, (Path("Packages") / package.name / path.relative_to(package)).as_posix())
        if license_file.is_file():
            archive.write(license_file, "LICENSE")
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        archive.writestr("IMPORTAR.txt", instructions)


def _portable_references(source, anatomy, output):
    """Localize known project resources. The Unity ZIP contains only the avatar and importer."""
    anatomy = deepcopy(anatomy)
    references = deepcopy(source["references"])
    directory = output / "referencias"
    copies = {}

    def copy_resource(value):
        if not value:
            return value
        original = Path(value).resolve(strict=True)
        if not original.is_file():
            raise ValueError("La referencia guardada debe ser un archivo.")
        if original not in copies:
            directory.mkdir(exist_ok=True)
            target = directory / f"recurso-{len(copies) + 1:03d}{original.suffix}"
            copyfile(original, target)
            copies[original] = str(target)
        return copies[original]

    for state in anatomy["views"].values():
        for key in ("image", "mask", "body_mask"):
            if key in state:
                state[key] = copy_resource(state[key])
    for key in ("review_references", "observed_reference_paths"):
        if key in anatomy:
            anatomy[key] = {name: copy_resource(path) for name, path in anatomy[key].items()}
    if anatomy.get("automatic_quality") == "draft":
        for key in ("source_hashes", "prepared_hashes"):
            anatomy.pop(key, None)
    if not anatomy.get("bundled_template") and anatomy.get("template"):
        anatomy["template"] = copy_resource(anatomy["template"])
    for region in references:
        region["path"] = copy_resource(region["path"])
    image = copy_resource(source.get("image")) or next(
        (view["image"] for view in anatomy["views"].values() if view.get("image")), None,
    )
    return image, references, anatomy


class DeliveryCancelled(Exception):
    """Cancellation requested between export stages."""


DELIVERY_STAGES = (
    "Validar proyecto", "Preparar geometría", "Optimizar geometría con validación",
    "Proyectar referencias y crear Base Color", "Generar rig principal",
    "Generar variantes del avatar", "Empaquetar para Unity y verificar archivos",
)

DELIVERY_PROFILES = {
    "Studio Quality": ("Studio Original", 0, 2048),
    "VRChat PC": ("VRChat PC Preserve Shape", 70000, 1024),
    "Low Resources": ("VRChat Mobile", 35000, 512),
}


def _texture_scene(scene, anatomy, root, resolution, cancelled):
    views = {}
    for name, record in anatomy.get("views", {}).items():
        if name not in ("front", "side", "back") or not record.get("image"):
            continue
        image = Path(record["image"])
        if not image.is_absolute():
            image = root / image
        views[name] = {"image": str(image), "projection": record.get("projection")}

    reports = []
    seen = set()
    for node in scene.graph.nodes_geometry:
        if cancelled is not None and cancelled.is_set():
            raise DeliveryCancelled()
        transform, geometry_name = scene.graph[node]
        if geometry_name in seen:
            continue
        seen.add(geometry_name)
        mesh = scene.geometry[geometry_name]
        material = getattr(mesh.visual, "material", None)
        if getattr(material, "baseColorTexture", None) is not None and getattr(mesh.visual, "uv", None) is not None:
            reports.append({
                "geometry": str(geometry_name),
                "status": "preserved",
                "base_color": "existing",
                "reference_views": [],
                "estimated_face_fraction": 0.0,
            })
            continue
        if views or getattr(mesh.visual, "kind", None) in ("face", "vertex"):
            textured, report = bake_reference_basecolor(
                mesh, views, resolution=resolution, cancelled=cancelled,
            )
            scene.geometry[geometry_name] = textured
            reports.append({"geometry": str(geometry_name), **report})
            continue
        raise ValueError(
            f"La geometría {geometry_name} no tiene textura, colores fuente ni referencia calibrada."
        )
    if not reports or not any(
        getattr(getattr(scene.geometry[name].visual, "material", None), "baseColorTexture", None) is not None
        for name in seen
    ):
        raise ValueError("La entrega no contiene ninguna textura Base Color exportable.")
    return reports


def _save_texture_files(scene, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    exported = []
    for node in scene.graph.nodes_geometry:
        _, geometry_name = scene.graph[node]
        mesh = scene.geometry[geometry_name]
        for channel, image in pbr_map_images(mesh).items():
            name = "".join(character if character.isalnum() or character in "-_" else "-"
                           for character in str(node)).strip("-") or "material"
            path = folder / f"{name}-{channel}.png"
            if not path.exists():
                with path.open("xb") as stream:
                    image.save(stream, format="PNG")
            exported.append({"node": str(node), "channel": channel, "path": str(path)})
    return exported


def _hash_file(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def delivery_inputs(project, source):
    anatomy = source.get("anatomy_setup") or {}
    paths = [project, source.get("model"), source.get("image")]
    if not anatomy.get("bundled_template"):
        paths.append(anatomy.get("template"))
    paths.extend(region["path"] for region in source["references"])
    paths.extend(view.get(key) for view in anatomy.get("views", {}).values()
                 for key in ("image", "mask", "body_mask"))
    for key in ("review_references", "observed_reference_paths"):
        paths.extend(anatomy.get(key, {}).values())
    return {str(path): _hash_file(path)
            for path in dict.fromkeys(Path(value).resolve() for value in paths if value)}


def verify_delivery(folder):
    folder = Path(folder)
    manifest = json.loads((folder / "integridad.json").read_text(encoding="utf-8"))
    expected = manifest["files"]
    required = {"Avatar.aeth", "avatar-modular.glb", "avatar-articulado.glb", "avatar-pc.glb",
                "avatar-cadenas-capilares.glb", "Unity-AETHRYX.zip", "procedencia.json"}
    actual = {path.relative_to(folder).as_posix(): _hash_file(path)
              for path in folder.rglob("*") if path.is_file() and path != folder / "integridad.json"}
    if not required.issubset(expected) or actual != expected:
        raise ValueError("La entrega tiene archivos faltantes o modificados.")
    return manifest


def build_reviewed_delivery(project, folder, *, profile="Studio Quality", on_stage=None, cancelled=None,
                            expected_inputs=None, on_inputs=None, on_output=None):
    started = perf_counter()
    if profile not in DELIVERY_PROFILES:
        raise ValueError("El perfil de entrega no es válido.")
    rig_profile, face_target, texture_resolution = DELIVERY_PROFILES[profile]

    def check_cancelled():
        if cancelled is not None and cancelled.is_set():
            raise DeliveryCancelled()

    def stage(index):
        check_cancelled()
        if on_stage is not None:
            on_stage(index, DELIVERY_STAGES[index])

    stage(0)
    source = load_project(project)
    inputs = delivery_inputs(project, source)
    if expected_inputs is not None and inputs != expected_inputs:
        raise ValueError("Las entradas cambiaron desde el primer intento. Registra una entrega nueva si deseas usar los cambios.")
    if on_inputs is not None:
        on_inputs(inputs)
    data = source.get("anatomy_setup")
    if not data or not data.get("views"):
        raise ValueError("El proyecto necesita un ajuste de Genesis guardado y revisado.")
    require_neural_review(data, source.get("model"))
    quality = data.get("automatic_quality")
    if quality != "draft" and any(view.get("suggested") for view in data["views"].values()):
        # A saved setup can contain reviewed suggestions. The caller confirms reuse explicitly.
        data = {**data, "reviewed_suggestions_reused": True}
    data = {**data, "export_hybrid": True, "export_rig": True, "repair_hair_in_poses": True}
    stage(1)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if source.get("model"):
        if Path(source["model"]).suffix.lower() != ".glb":
            raise ValueError("El modelo editable guardado debe estar en GLB para preparar la entrega.")
        output = Path(mkdtemp(prefix="evolution-", dir=folder))
        if on_output is not None:
            on_output(output)
        modular = output / "avatar-modular.glb"
        copyfile(source["model"], modular)
    else:
        report = {}
        body, patches, errors = reconstruct_data(data, deformation_report=report)
        base, _ = export_studio_reconstruction(
            folder, data, body, patches, report, errors, check_cancelled=check_cancelled,
            preserve_partial=quality == "draft",
        )
        output = base.parent
        if on_output is not None:
            on_output(output)
        modular = output / "avatar-modular.glb"
    scene = trimesh.load(modular, force="scene", process=False)
    articulated = output / "avatar-articulado.glb"
    hidden = source.get("hidden_components", []) if source.get("model") else []
    if hidden:
        avatar = ModularAvatar(scene, hidden)
        visible = trimesh.Scene({name: avatar.get(name, world=True) for name in avatar.nodes
                                 if name not in avatar.hidden or name == BODY})
        visible.metadata.update(scene.metadata)
        scene = visible
    stage(2)
    if face_target and BODY in scene.graph.nodes_geometry:
        _, geometry_name = scene.graph[BODY]
        body, optimization = adaptive_retopologize_mesh(
            scene.geometry[geometry_name], face_target, cancelled=cancelled,
        )
        if optimization["status"] == "cancelled":
            raise DeliveryCancelled()
        if optimization["status"] == "available":
            scene.geometry[geometry_name] = body
    else:
        optimization = {
            "status": "preserved",
            "reason": "Studio Quality conserva la geometría fuente." if not face_target
            else "No se encontró un nodo cuerpo-base para optimización adaptativa.",
        }
    stage(3)
    texture_reports = _texture_scene(scene, data, Path(project).resolve().parent,
                                     texture_resolution, cancelled)
    texture_files = _save_texture_files(scene, output / "texturas")
    estimate_face = data.get("geometry_source") != "charactergen"
    stage(4)
    if not articulated.is_file():
        export_rigged_avatar(scene, articulated, profile=rig_profile,
                             estimate_face=estimate_face)
    stage(5)
    pc = output / "avatar-pc.glb"
    export_rigged_avatar(scene, pc, profile="VRChat PC Preserve Shape", estimate_face=estimate_face)
    chain_variant = output / "avatar-cadenas-capilares.glb"
    export_rigged_avatar(scene, chain_variant, profile="VRChat PC Adaptive Hair Chains", estimate_face=estimate_face)
    stage(6)
    package_for_unity(articulated, output / "Unity-AETHRYX.zip", hair_chains=chain_variant)
    image, references, data = _portable_references(source, data, output)
    save_project(output / "Avatar.aeth", image=image, model=modular, output=articulated,
                 **source["settings"], references=references, anatomy_setup=data,
                 hidden_components=hidden)
    provenance = {
        "geometry": ("saved_modular_project" if source.get("model") else
                     "automatic_genesis_draft" if quality == "draft" else "reviewed_genesis_reconstruction"),
        "geometry_source": data.get("geometry_source", "legacy_saved_mesh" if source.get("model") else "fitted_template"),
        "reference_processing": data.get("reference_processing", "legacy_unspecified"),
        "source_front_axis": data.get("source_front_axis"),
        "neural_body_review": data.get("neural_body_review"),
        "anatomy_observations": list(data["views"]),
        "anchor_evidence": {
            name: {"sources": view.get("landmark_sources", {}),
                   "reviewed": view.get("reviewed_landmarks", [])}
            for name, view in data["views"].items()
        },
        "profile": data.get("profile"),
        "profile_selection": data.get("profile_selection"),
        "rigging": "native_genesis",
        "facial_channels": "estimated" if estimate_face else "absent_unverified",
        "generation_profile": profile,
        "automatic_quality": quality,
        "automatic_evidence": data.get("automatic_evidence"),
        "unity_import_verified": False,
        "unity_humanoid_validated": False,
        "vrchat_certified": False,
        "geometry_optimization": optimization,
        "textures": texture_reports,
        "texture_files": texture_files,
        "hair_chain_variant_profile": "VRChat PC Adaptive Hair Chains",
        "variants": ["editable", "articulated", "pc", "hair_chains"],
    }
    validate_finite_json(provenance, "Procedencia")
    (output / "procedencia.json").write_text(json.dumps(
        provenance, ensure_ascii=False, indent=2, allow_nan=False,
    ), encoding="utf-8")
    check_cancelled()
    if delivery_inputs(project, source) != inputs:
        raise ValueError("Las entradas cambiaron durante la preparación.")
    audits = {path.name: inspect_avatar_glb(path) for path in (articulated, pc, chain_variant)}
    if any(not audit["valid_native_glb"] for audit in audits.values()):
        raise ValueError("Una variante articulada no superó la auditoría GLB.")
    if not any(audit.get("base_color_materials", 0) for audit in audits.values()):
        raise ValueError("El avatar exportado no tiene materiales Base Color.")
    with ZipFile(output / "Unity-AETHRYX.zip") as archive:
        if archive.testzip() is not None:
            raise ValueError("Falló la verificación del ZIP de Unity.")
    files = {path.relative_to(output).as_posix(): _hash_file(path)
             for path in output.rglob("*") if path.is_file()}
    integrity = {
        "inputs": inputs, "files": files, "audits": audits, "seconds": perf_counter() - started,
    }
    validate_finite_json(integrity, "Integridad")
    (output / "integridad.json").write_text(json.dumps(
        integrity, ensure_ascii=False, indent=2, allow_nan=False,
    ), encoding="utf-8")
    verify_delivery(output)
    check_cancelled()
    return output
