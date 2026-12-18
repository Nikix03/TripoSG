"""Import a verified AETHRYX delivery into a fresh Unity project."""

import json
import os
from pathlib import Path
import re
from shutil import copyfile, copytree
import subprocess
from tempfile import mkdtemp
from zipfile import ZipFile

from aethryx_delivery import verify_delivery
from aethryx_geometry_recovery import sha256_file
from aethryx_runtime import find_script, find_unity_package


NIKI_EDITION_PACKAGES = (
    "com.poiyomi.toon", "com.poiyomi.thryeditor", "com.vrcfury.vrcfury",
    "nadena.dev.modular-avatar", "nadena.dev.ndmf", "com.anatawa12.avatar-optimizer",
    "vrchat.blackstartx.gesture-manager", "lyuma.av3emulator", "dev.vrlabs.av3manager",
    "com.llealloo.audiolink", "vrchat.jordo.easyquestswitch",
)


def unity_editors():
    installs = {}
    for variable in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        base = os.environ.get(variable)
        if not base:
            continue
        for editor in (Path(base) / "Unity" / "Hub" / "Editor").glob("*/Editor/Unity.exe"):
            if editor.is_file():
                installs.setdefault(editor.parent.parent.name, editor)
    return installs


def inspect_creator_companion_project(project):
    """Read the Editor and resolved SDK versions of a selected VCC project."""
    root = Path(project)
    version_text = (root / "ProjectSettings/ProjectVersion.txt").read_text(encoding="utf-8-sig")
    version = re.search(r"(?m)^m_EditorVersion:\s*(\S+)", version_text)
    vpm = json.loads((root / "Packages/vpm-manifest.json").read_text(encoding="utf-8-sig"))
    expected = ("com.vrchat.base", "com.vrchat.avatars")
    if version is None or not isinstance(vpm.get("dependencies"), dict):
        raise ValueError("Los manifiestos del proyecto están incompletos.")
    resolved = {}
    for name in (*expected, *NIKI_EDITION_PACKAGES):
        manifest = root / "Packages" / name / "package.json"
        if manifest.is_file():
            package = json.loads(manifest.read_text(encoding="utf-8-sig"))
            if package.get("name") != name:
                raise ValueError(f"El paquete local no coincide con {name}.")
            resolved[name] = package["version"]
    warnings = []
    if version[1] != "2022.3.22f1":
        warnings.append("La referencia validada para este puente es Unity 2022.3.22f1.")
    if "com.vrchat.avatars" not in vpm["dependencies"]:
        warnings.append("VPM no declara el SDK de Avatars.")
    if any(name not in resolved for name in expected):
        warnings.append("Faltan paquetes locales del SDK. Resuélvelos en Creator Companion.")
    elif resolved[expected[0]] != resolved[expected[1]]:
        warnings.append("Las versiones instaladas de Base y Avatars difieren.")
    return {"unity": version[1], "sdk": {name: resolved[name] for name in expected if name in resolved},
            "community": {name: resolved.get(name) for name in NIKI_EDITION_PACKAGES}, "warnings": warnings}


def unity_license_diagnosis(log):
    """Summarize the licensing failure without exposing IPC channel identifiers."""
    try:
        with Path(log).open("rb") as stream:
            stream.seek(max(0, Path(log).stat().st_size - 65536))
            lines = stream.read().decode("utf-8", errors="replace").casefold()
    except OSError:
        return "Falta el registro para identificar la causa."
    if "no valid unity editor license found" in lines or "license is not active" in lines:
        return "El Editor requiere una licencia activa. Revisa la licencia y la sesión en Unity Hub."
    if "licensingclient" in lines and "ipc channel" in lines and "timed-out" in lines:
        return "El Editor agotó el tiempo de espera del canal IPC de Unity Licensing Client."
    return "El registro disponible carece de una causa de licencias identificable."


def import_in_isolated_unity(delivery, project_root, *, on_project=None):
    delivery = Path(delivery).resolve()
    integrity = verify_delivery(delivery)
    with ZipFile(delivery / "Unity-AETHRYX.zip") as archive:
        with archive.open("manifest.json") as stream:
            manifest = json.loads(stream.read(65537))
    version = manifest["dependencies"]["unity_reference"]
    if not re.fullmatch(r"\d+\.\d+\.\d+[abfp]\d+", version):
        raise ValueError("La entrega declara una versión de Unity inválida.")
    editor = unity_editors().get(version)
    if editor is None:
        raise FileNotFoundError(f"Unity {version} no está en las rutas de instalación de Unity Hub.")
    package = find_unity_package()
    smoke = find_script("scripts/AethryxBridgeSmoke.cs")
    if package is None or smoke is None:
        raise FileNotFoundError("Falta el puente Unity o el ensayo de importación de Studio.")
    project_root = Path(project_root).resolve()
    project_root.mkdir(parents=True, exist_ok=True)
    project = Path(mkdtemp(prefix="genesis-unity-", dir=project_root))
    if on_project:
        on_project(project)
    (project / "Assets" / "Editor").mkdir(parents=True)
    (project / "ProjectSettings").mkdir()
    source = project / "avatar-articulado.glb"
    copyfile(delivery / source.name, source)
    if sha256_file(source) != integrity["files"][source.name]:
        raise ValueError("El GLB cambió mientras se preparaba el proyecto aislado.")
    copyfile(smoke, project / "Assets" / "Editor" / smoke.name)
    copytree(package, project / "Packages" / package.name)
    (project / "Packages" / "manifest.json").write_text('{"dependencies":{}}\n', encoding="utf-8")
    (project / "ProjectSettings" / "ProjectVersion.txt").write_text(
        f"m_EditorVersion: {version}\n", encoding="utf-8",
    )
    log = project / "Editor.log"
    environment = {**os.environ, "AETHRYX_UNITY_FIXTURE": str(source)}
    try:
        result = subprocess.run(
            [str(editor), "-batchmode", "-nographics", "-projectPath", str(project),
             "-executeMethod", "AethryxBridgeSmoke.TestGeneratedAvatar", "-logFile", str(log)],
            env=environment, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=240,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Unity superó el tiempo límite. Consulta {log}.") from exc
    if result.returncode == 199:
        raise RuntimeError(f"Unity abortó en el cliente de licencias (199). "
                           f"{unity_license_diagnosis(log)} Consulta {log}.")
    if result.returncode:
        raise RuntimeError(f"Unity terminó con código {result.returncode}. "
                           f"{unity_license_diagnosis(log)} Consulta {log}.")
    prefabs = list((project / "Assets" / "AETHRYX").glob("*/GenesisAvatar.prefab"))
    if len(prefabs) != 1 or "AETHRYX_GENERATED_IMPORT" not in log.read_text(encoding="utf-8", errors="replace"):
        raise ValueError(f"Unity terminó sin una importación Humanoid verificada. Consulta {log}.")
    return project, prefabs[0]

def inspect_blender_fbx(source, project_root):
    """Create a disposable FBX review. Never select an existing production project."""
    source = Path(source).resolve()
    report = json.loads(source.with_name(source.name+".quality.json").read_text(encoding="utf8"))
    if (source.suffix.lower() != ".fbx" or report.get("format") != ".fbx" or
            report.get("status") != "complete" or report.get("sha256") != sha256_file(source)):
        raise ValueError("El FBX no coincide con el informe de Blender.")
    editor = unity_editors().get("2022.3.22f1")
    if not editor:
        raise FileNotFoundError("Falta el editor de revisión Unity 2022.3.22f1.")
    Path(project_root).mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="Genesis-FBX-", dir=project_root)).resolve()
    project = folder/"Review"

    def execute(stage, *args):
        log = folder/(stage+".log")
        result = subprocess.run([str(editor), "-batchmode", "-nographics", "-quit",
            "-logFile", str(log), *args], timeout=300, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if result.returncode:
            raise RuntimeError(f"Unity {result.returncode}. {unity_license_diagnosis(log)} {log}")

    execute("create", "-createProject", str(project))
    assets = project/"Assets"
    (assets/"Editor").mkdir(exist_ok=True)
    copyfile(source, assets/"Review.fbx")
    if sha256_file(assets/"Review.fbx") != report["sha256"]:
        raise ValueError("Copia FBX inconsistente")
    (assets/"Editor/GenesisProbe.cs").write_text("""
using UnityEditor;
using UnityEngine;
public static class GenesisProbe {
    public static void Check() {
        const string path = "Assets/Review.fbx";
        var importer=(ModelImporter)AssetImporter.GetAtPath(path);
        AssetDatabase.CreateFolder("Assets","Textures");
        importer.ExtractTextures("Assets/Textures");
        AssetDatabase.Refresh();
        importer.materialImportMode=ModelImporterMaterialImportMode.ImportStandard;
        importer.animationType=ModelImporterAnimationType.Human;
        importer.avatarSetup=ModelImporterAvatarSetup.CreateFromThisModel;
        importer.SaveAndReimport();
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (!model) throw new System.Exception("No FBX");
        int bones=0, uv=0, shapes=0, materials=0, textured=0;
        foreach (var r in model.GetComponentsInChildren<Renderer>(true)) {
            var skin=r as SkinnedMeshRenderer;
            var mesh=skin ? skin.sharedMesh : r.GetComponent<MeshFilter>()?.sharedMesh;
            if (!mesh) continue;
            if (skin) bones+=skin.bones.Length;
            uv+=mesh.uv.Length;
            shapes+=mesh.blendShapeCount;
            foreach (var m in r.sharedMaterials) {
                if (!m) continue;
                ++materials;
                if (m.mainTexture) ++textured;
            }
        }
        bool human=false;
        foreach (var a in AssetDatabase.LoadAllAssetsAtPath(path))
            if (a is Avatar avatar && avatar.isValid && avatar.isHuman) human=true;
        var instance=(GameObject)PrefabUtility.InstantiatePrefab(model);
        var animator=instance.GetComponentInChildren<Animator>();
        float moved=0;
        if (animator && animator.isHuman) {
            var arm=animator.GetBoneTransform(HumanBodyBones.LeftUpperArm);
            var skin=instance.GetComponentInChildren<SkinnedMeshRenderer>();
            if (arm && skin) {
                var baked=new Mesh();
                skin.BakeMesh(baked);
                var before=baked.vertices;
                arm.localRotation*=Quaternion.AngleAxis(15,Vector3.forward);
                skin.BakeMesh(baked);
                var after=baked.vertices;
                for(int i=0;i<before.Length;++i)
                    moved=Mathf.Max(moved,Vector3.Distance(before[i],after[i]));
                Object.DestroyImmediate(baked);
            }
        }
        Object.DestroyImmediate(instance);
        var prefab=PrefabUtility.SaveAsPrefabAsset(model, "Assets/GenesisReview.prefab");
        if (!prefab) throw new System.Exception("No prefab");
        System.IO.File.WriteAllText(Application.dataPath+"/../quality.txt",
            $"Bones={bones} UV={uv} Shapes={shapes} Materials={materials} Textured={textured} Humanoid={human} ArmDelta={moved}");
    }
}
""", encoding="utf8")
    execute("check", "-projectPath", str(project), "-executeMethod", "GenesisProbe.Check")
    if not (assets/"GenesisReview.prefab").is_file():
        raise RuntimeError(f"Falta el prefab. Consulta {folder}")
    return project, (project/"quality.txt").read_text(encoding="utf8")
