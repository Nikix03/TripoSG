"""Per-component glTF material maps and UV validation."""

from pathlib import Path

import numpy as np
from PIL import Image
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals
from trimesh.visual.color import ColorVisuals


CHANNELS = {
    "base": "Color base", "normal": "Normal", "roughness": "Rugosidad",
    "metallic": "Metalizado", "occlusion": "Oclusión", "emissive": "Emisión",
}
RESOLUTIONS = (512, 1024, 2048, 4096)


def refine_surface(image, skin_weight, details, skin_tone=(233,196,187)):
    """Harmonize selected skin and enhance existing detail inside an independent mask."""
    import cv2
    out=np.asarray(image).copy()
    if out.dtype!=np.uint8 or out.ndim!=3 or out.shape[2] not in (3,4):
        raise ValueError("Se requiere una textura RGB o RGBA de 8 bits.")
    if skin_weight.shape!=out.shape[:2] or details.shape!=out.shape[:2]:
        raise ValueError("Las máscaras deben tener el tamaño del atlas.")
    rgb=out[:,:,:3]
    detail=np.asarray(details,bool)
    sharpened=cv2.addWeighted(rgb,1.55,cv2.GaussianBlur(rgb,(0,0),1.4),-.55,0)
    rgb[detail]=sharpened[detail]
    selected=skin_weight>0
    weight=np.clip(skin_weight[selected],0,1)[:,None]
    tone=np.clip((rgb[selected].mean(1,keepdims=True)-164)*.55+np.asarray(skin_tone),0,255)
    rgb[selected]=rgb[selected]*(1-weight)+tone*weight
    return out


def color_gradient(top, bottom, resolution=512):
    first = np.asarray(Image.new("RGB", (1, 1), top))[0, 0]
    last = np.asarray(Image.new("RGB", (1, 1), bottom))[0, 0]
    blend = np.linspace(1, 0, resolution)[:, None, None]
    return Image.fromarray(np.repeat(np.rint(blend * first + (1 - blend) * last), 4, axis=1).astype(np.uint8))


def woven_normal_map():
    """A tiled tangent-space normal map for the warp and weft of fitted cloth."""
    grid = np.linspace(0, 2 * np.pi * 48, 512, endpoint=False)
    x, y = np.meshgrid(grid, grid)
    dx = .18 * np.cos(x) * (.7 + .3 * np.cos(y))
    dy = .18 * np.cos(y) * (.7 - .3 * np.cos(x))
    normal = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return Image.fromarray(np.rint((normal * .5 + .5) * 255).astype(np.uint8))


def update_pbr_maps(mesh, layers, resolution=1024, alpha_mode="OPAQUE", cutoff=.5):
    """Replace supplied channels while preserving unrelated channels and mesh UVs."""
    if resolution not in RESOLUTIONS or alpha_mode not in ("OPAQUE", "MASK", "BLEND") or not 0 <= cutoff <= 1:
        raise ValueError("Resolución, modo alfa o corte inválidos.")
    uv = getattr(mesh.visual, "uv", None)
    if uv is None or np.shape(uv) != (len(mesh.vertices), 2) or not np.isfinite(uv).all():
        raise ValueError("Genera coordenadas UV válidas antes de incorporar mapas.")
    current = getattr(mesh.visual, "material", None)
    material = current.copy() if isinstance(current, PBRMaterial) else PBRMaterial()
    side = (resolution, resolution)
    fields = {"base": ("baseColorTexture", "RGBA"), "normal": ("normalTexture", "RGB"),
              "occlusion": ("occlusionTexture", "L"), "emissive": ("emissiveTexture", "RGB")}
    for channel, (field, mode) in fields.items():
        if channel in layers:
            setattr(material, field, layers[channel].convert(mode).resize(side, Image.Resampling.BILINEAR))
    if "base" in layers:
        material.baseColorFactor = [255, 255, 255, 255]
    if "emissive" in layers:
        material.emissiveFactor = [1., 1., 1.]
    if "roughness" in layers or "metallic" in layers:
        existing = material.metallicRoughnessTexture
        if existing is not None:
            channels = list(existing.convert("RGB").resize(side, Image.Resampling.BILINEAR).split())
        else:
            channels = [Image.new("L", side, 255) for _ in range(3)]
        for index, key, field in ((1, "roughness", "roughnessFactor"), (2, "metallic", "metallicFactor")):
            if key in layers:
                channels[index] = layers[key].convert("L").resize(side, Image.Resampling.BILINEAR)
                setattr(material, field, 1.)
        material.metallicRoughnessTexture = Image.merge("RGB", channels)
    material.alphaMode = alpha_mode
    material.alphaCutoff = cutoff if alpha_mode == "MASK" else None
    mesh.visual = TextureVisuals(uv=np.asarray(uv).copy(), material=material)
    return mesh


def pbr_map_images(mesh):
    material = getattr(mesh.visual, "material", None)
    fields = {"base": "baseColorTexture", "normal": "normalTexture",
              "occlusion": "occlusionTexture", "emissive": "emissiveTexture"}
    result = {channel: texture.copy() for channel, field in fields.items()
              if (texture := getattr(material, field, None)) is not None}
    combined = getattr(material, "metallicRoughnessTexture", None)
    if combined is not None:
        _, result["roughness"], result["metallic"] = combined.convert("RGB").split()
    return result


def transform_uv(mesh, scale, offset):
    uv = getattr(mesh.visual, "uv", None)
    if uv is None:
        raise ValueError("La pieza no tiene UV.")
    if not np.isfinite([*scale, *offset]).all() or np.any(np.asarray(scale) <= 0):
        raise ValueError("La transformación UV requiere escalas positivas.")
    mesh.visual.uv = uv * scale + offset
    return mesh


def unwrap_uv(mesh):
    """Generate a packed xatlas UV layout while preserving surface positions and normals."""
    try:
        import xatlas
    except ImportError as exc:
        raise ValueError("La generación de atlas UV requiere xatlas en el entorno local.") from exc
    source = getattr(mesh.visual, "material", None)
    maps = ("baseColorTexture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture",
            "emissiveTexture", "image")
    if any(getattr(source, name, None) is not None for name in maps):
        raise ValueError("Genera el atlas antes de colocar texturas. Los mapas existentes se conservan.")
    if not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError("La pieza no contiene triángulos válidos.")
    atlas = xatlas.Atlas()
    vertices = np.ascontiguousarray(mesh.vertices, dtype=np.float32)
    faces = np.ascontiguousarray(mesh.faces, dtype=np.uint32)
    atlas.add_mesh(vertices, faces)
    packing = xatlas.PackOptions()
    packing.resolution = 1024
    packing.padding = 4
    atlas.generate(pack_options=packing)
    source_index, indices, uv = atlas[0]
    if not np.array_equal(source_index[indices], faces):
        raise ValueError("El atlas cambió el orden o la orientación de los triángulos.")
    material = source.copy() if isinstance(source, PBRMaterial) else PBRMaterial()
    if source is None and getattr(mesh.visual, "kind", None) in ("vertex", "face"):
        raise ValueError("La pieza ya contiene colores proyectados. Consérvalos o crea una copia para texturizar.")
    result = trimesh.Trimesh(vertices=mesh.vertices[source_index], faces=indices, process=False,
                             vertex_normals=mesh.vertex_normals[source_index],
                             visual=TextureVisuals(uv=uv, material=material))
    result.metadata.update(mesh.metadata)
    result.metadata["aethryx_uv_projection"] = "xatlas"
    return result


def uv_quality(mesh, samples=256):
    """Sample overlaps at pixel centers within the main UV tile."""
    uv = getattr(mesh.visual, "uv", None)
    if uv is None or not np.isfinite(uv).all():
        raise ValueError("La pieza no tiene UV finitas.")
    triangles = np.asarray(uv)[mesh.faces]
    e1, e2 = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    determinants = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    valid = (np.abs(determinants) > 1e-12) & (mesh.area_faces > 1e-12)
    coverage = np.zeros((samples, samples), dtype=np.uint16)
    for tri, first, second, determinant in zip(triangles[valid], e1[valid], e2[valid], determinants[valid]):
        lo = np.clip(np.floor(tri.min(axis=0) * samples).astype(int), 0, samples)
        hi = np.clip(np.ceil(tri.max(axis=0) * samples).astype(int), 0, samples)
        if np.any(hi <= lo):
            continue
        x = (np.arange(lo[0], hi[0])[None, :] + .5) / samples - tri[0, 0]
        y = (np.arange(lo[1], hi[1])[:, None] + .5) / samples - tri[0, 1]
        a = (x * second[1] - y * second[0]) / determinant
        b = (first[0] * y - first[1] * x) / determinant
        coverage[lo[1]:hi[1], lo[0]:hi[0]] += (a > 1e-9) & (b > 1e-9) & (a + b < 1 - 1e-9)
    ratios = np.abs(determinants[valid]) / mesh.area_faces[valid]
    distortion = np.abs(np.log2(ratios / np.median(ratios))) if len(ratios) else []
    covered = int(np.count_nonzero(coverage))
    return {"triangles": len(triangles), "degenerate": int((~valid).sum()),
            "outside_vertices": int(np.any((uv < 0) | (uv > 1), axis=1).sum()),
            "overlap_fraction": np.count_nonzero(coverage > 1) / covered if covered else 0.,
            "area_distortion_p95_stops": float(np.quantile(distortion, .95)) if len(ratios) else None}


def save_pbr_maps(mesh, folder):
    images = pbr_map_images(mesh)
    if not images:
        raise ValueError("El material no tiene mapas PNG para exportar.")
    folder = Path(folder)
    if any((folder / f"{key}.png").exists() for key in images):
        raise FileExistsError("Elige una carpeta sin archivos con esos nombres.")
    for key, image in images.items():
        with (folder / f"{key}.png").open("xb") as output:
            image.save(output, format="PNG")
    return len(images)


def orthographic_reference_projection(bounds, image_path, view):
    """Fit one cropped character view to a shared three-dimensional body bound."""
    if view not in ("front", "side", "back"):
        raise ValueError("La vista requiere frontal, lateral o posterior.")
    with Image.open(image_path) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        alpha = np.asarray(image.getchannel("A")) if "A" in image.getbands() else None
    lower, upper = np.asarray(bounds, dtype=np.float64)
    extent = np.maximum(upper - lower, 1e-9)
    height, width = rgb.shape[:2]
    foreground = alpha > 8 if alpha is not None and alpha.min() < 255 else None
    if foreground is None:
        corners = np.asarray([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]], dtype=float)
        background = np.median(corners, axis=0)
        foreground = np.max(np.abs(rgb.astype(float) - background), axis=2) > 24
    ys, xs = np.nonzero(foreground)
    if len(xs) >= 32 and .01 <= len(xs) / foreground.size <= .98:
        x0, y0, x1, y1 = float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)
    else:
        x0, y0, x1, y1 = 0., 0., float(width), float(height)
    axis, sign = (0, 1) if view == "front" else ((0, -1) if view == "back" else (2, -1))
    scale_x = (x1 - x0) / extent[axis]
    scale_y = (y1 - y0) / extent[1]
    matrix = np.zeros((2, 4), dtype=np.float64)
    matrix[0, axis] = sign * scale_x
    matrix[0, 3] = x0 - matrix[0, axis] * (lower[axis] if sign > 0 else upper[axis])
    matrix[1, 1] = -scale_y
    matrix[1, 3] = y0 + scale_y * upper[1]
    return matrix


def bake_reference_basecolor(mesh, views, *, projections=None, resolution=1024, cancelled=None):
    """Bake calibrated reference colors into a packed UV atlas.

    Faces not visible in any supplied view retain source colors or receive a
    sampled reference median and are marked as estimated in the report.
    """
    from PIL import ImageDraw
    from trimesh.visual.color import vertex_to_face_color
    from trimesh.visual.material import PBRMaterial

    if type(resolution) is not int or resolution < 64 or resolution > 4096:
        raise ValueError("La resolución de textura debe estar entre 64 y 4096.")
    if not isinstance(views, dict) or set(views) - {"front", "side", "back"}:
        raise ValueError("Las referencias de textura deben ser frontal, lateral o posterior.")
    source = mesh.copy()
    visual = source.visual
    material = getattr(visual, "material", None)
    existing = getattr(material, "baseColorTexture", None)
    uv = getattr(visual, "uv", None)
    if existing is not None and uv is not None and np.shape(uv) == (len(source.vertices), 2):
        return source, {
            "status": "preserved",
            "base_color": "existing",
            "reference_views": [],
            "estimated_face_fraction": 0.0,
            "texture_resolution": list(existing.size),
        }

    face_colors = None
    if getattr(visual, "kind", None) == "face" and len(getattr(visual, "face_colors", ())):
        face_colors = np.asarray(visual.face_colors, dtype=np.uint8).copy()
    elif getattr(visual, "kind", None) == "vertex" and len(getattr(visual, "vertex_colors", ())):
        face_colors = vertex_to_face_color(visual.vertex_colors, source.faces)

    if uv is not None and np.shape(uv) == (len(source.vertices), 2) and np.isfinite(uv).all():
        atlas_mesh = source
        atlas_uv = np.asarray(uv, dtype=np.float64).copy()
    else:
        maps = ("baseColorTexture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture",
                "emissiveTexture", "image")
        if any(getattr(material, name, None) is not None for name in maps):
            raise ValueError("Genera UV antes de proyectar; los mapas existentes requieren un atlas compatible.")
        atlas_input = source.copy()
        atlas_input.visual = ColorVisuals(mesh=atlas_input)
        atlas_mesh = unwrap_uv(atlas_input)
        atlas_uv = np.asarray(atlas_mesh.visual.uv, dtype=np.float64).copy()
    face_colors = face_colors if face_colors is not None else np.zeros((len(source.faces), 4), dtype=np.uint8)
    if face_colors.shape != (len(source.faces), 4):
        raise ValueError("Los colores fuente no corresponden a las caras.")

    reference_data = {}
    for name, value in views.items():
        record = value if isinstance(value, dict) else {"image": value}
        image_path = record.get("image")
        if not image_path:
            raise ValueError(f"La vista {name} no contiene una imagen.")
        with Image.open(image_path) as image:
            rgb_image = image.convert("RGB")
            rgb = np.asarray(rgb_image, dtype=np.uint8)
            alpha = np.asarray(image.getchannel("A")) if "A" in image.getbands() else None
        bounds = np.asarray(source.bounds, dtype=np.float64)
        projection = record.get("projection")
        if projection is None and projections is not None:
            projection = projections.get(name)
        if projection is None:
            projection = orthographic_reference_projection(bounds, image_path, name)
        projection = np.asarray(projection, dtype=np.float64)
        if projection.shape != (2, 4) or not np.isfinite(projection).all():
            raise ValueError(f"La proyección de {name} debe ser una matriz finita 2×4.")
        direction = -np.cross(projection[0, :3], projection[1, :3])
        length = np.linalg.norm(direction)
        if length <= 1e-10:
            raise ValueError(f"La vista {name} no define una dirección de cámara.")
        reference_data[name] = (rgb, alpha, projection, direction / length)

    face_count = len(source.faces)
    centers = np.asarray(source.triangles_center)
    normals = np.asarray(source.face_normals)
    colors = face_colors.copy()
    observed = np.zeros(face_count, dtype=bool)
    visible_colors = []
    if reference_data:
        names = list(reference_data)
        directions = np.asarray([reference_data[name][3] for name in names])
        facing = normals @ directions.T
        selected_views = np.argmax(facing, axis=1)
        best_facing = np.max(facing, axis=1)
        for index, name in enumerate(names):
            if cancelled is not None and cancelled.is_set():
                raise InterruptedError("Texturizado cancelado; la escena de origen permanece intacta.")
            rgb, alpha, projection, _ = reference_data[name]
            selected = (selected_views == index) & (best_facing > 1e-6)
            face_indices = np.flatnonzero(selected)
            if not len(face_indices):
                continue
            pixels = np.rint(centers[face_indices] @ projection[:, :3].T + projection[:, 3]).astype(int)
            x, y = pixels.T
            height, width = rgb.shape[:2]
            inside = (x >= 0) & (y >= 0) & (x < width) & (y < height)
            if alpha is not None:
                valid_indices = np.flatnonzero(inside)
                inside[valid_indices] &= alpha[y[valid_indices], x[valid_indices]] > 8
            valid = face_indices[inside]
            if len(valid):
                sample_pixels = pixels[inside]
                sampled = rgb[sample_pixels[:, 1], sample_pixels[:, 0]]
                colors[valid, :3] = sampled
                colors[valid, 3] = 255
                observed[valid] = True
                visible_colors.append(sampled)

    estimated = ~observed
    if estimated.any():
        if np.any(colors[estimated, :3]):
            colors[estimated, 3] = 255
        elif visible_colors:
            colors[estimated, :3] = np.rint(np.median(np.concatenate(visible_colors), axis=0)).astype(np.uint8)
            colors[estimated, 3] = 255
        elif isinstance(material, PBRMaterial):
            factor = np.asarray(material.baseColorFactor, dtype=np.uint8)
            colors[estimated] = factor
        else:
            raise ValueError("No hay color fuente ni superficies visibles en las referencias.")

    canvas = Image.new("RGBA", (resolution, resolution), (128, 128, 128, 255))
    draw = ImageDraw.Draw(canvas)
    uv_faces = atlas_uv[atlas_mesh.faces]
    for index, (triangle, color) in enumerate(zip(uv_faces, colors)):
        if index % 20000 == 0 and cancelled is not None and cancelled.is_set():
            raise InterruptedError("Texturizado cancelado; la escena de origen permanece intacta.")
        points = [
            (int(np.clip(round(float(point[0]) * (resolution - 1)), 0, resolution - 1)),
             int(np.clip(round((1. - float(point[1])) * (resolution - 1)), 0, resolution - 1)))
            for point in triangle
        ]
        draw.polygon(points, fill=tuple(int(channel) for channel in color))
    pbr = material.copy() if isinstance(material, PBRMaterial) else PBRMaterial()
    pbr.name = pbr.name or "AETHRYX Base Color"
    pbr.baseColorFactor = [255, 255, 255, 255]
    pbr.baseColorTexture = canvas.convert("RGB")
    if pbr.metallicFactor is None:
        pbr.metallicFactor = 0.0
    pbr.roughnessFactor = 0.72 if pbr.roughnessFactor is None else pbr.roughnessFactor
    atlas_mesh.visual = TextureVisuals(uv=atlas_uv, material=pbr)
    atlas_mesh.metadata["aethryx_uv_projection"] = "xatlas"
    atlas_mesh.metadata["aethryx_texture_estimated_fraction"] = float(estimated.mean())
    return atlas_mesh, {
        "status": "available",
        "base_color": "reference projection" if reference_data else "source vertex/face colors",
        "reference_views": list(reference_data),
        "estimated_face_fraction": float(estimated.mean()),
        "texture_resolution": [resolution, resolution],
    }


def uv_surface_samples(vertices, uv, faces, size):
    """Sample a glTF atlas at pixel centers. Empty gutters have no semantic label."""
    import cv2
    coords = np.asarray(uv, float)*size-.5
    if not np.isfinite(coords).all() or size not in RESOLUTIONS:
        raise ValueError("Atlas o resolución inválidos")
    index = np.full((size, size), -1, np.int32)
    for i, poly in enumerate(np.rint(coords[faces]*16).astype(np.int32)):
        cv2.fillConvexPoly(index, poly, i, shift=4)
    xyz = np.zeros((size, size, 3), np.float32)
    for start in range(0, size, 64):
        y, x = np.where(index[start:start+64] >= 0)
        y += start
        ids = faces[index[y, x]]
        a, b, c = coords[ids].transpose(1,0,2)
        v, w, q = b-a, c-a, np.column_stack((x,y))-a
        def determinant(u, t):
            return u[:,0]*t[:,1]-u[:,1]*t[:,0]
        det = determinant(v,w)
        good = abs(det)>1e-9
        det[~good] = 1
        s, t = determinant(q,w)/det, determinant(v,q)/det
        weights = np.stack([1-s-t,s,t], axis=1)
        good &= weights.min(1) >= -.001
        index[y[~good], x[~good]] = -1
        xyz[y[good],x[good]] = np.einsum('ij,ijk->ik',weights[good],vertices[ids[good]])
    return xyz, index>=0


def project_ornament(base, xyz, mask, reference, crop, center, scale, angle=0):
    """Orthographic local layer. Keep bright ornament strokes, reject dark lighting."""
    import cv2
    x,y = xyz[mask,:2].T-center[:,None]
    c,s = np.cos(angle), np.sin(angle)
    u,v = (x*c+y*s)/scale[0]+.5, .5-(y*c-x*s)/scale[1]
    inside = (u>0)&(u<1)&(v>0)&(v<1)
    x0,y0,x1,y1 = crop
    patch = np.asarray(reference.crop(crop).convert("RGB"), np.float32)
    luma = patch.mean(2)
    strokes = np.clip((luma-cv2.GaussianBlur(luma,(0,0),2)-8)/45,0,1)
    alpha = np.zeros(mask.shape, np.float32)
    yy,xx = np.where(mask)
    alpha[yy[inside],xx[inside]] = strokes[(v[inside]*(y1-y0)).astype(int),
                                          (u[inside]*(x1-x0)).astype(int)]
    a = alpha[mask,None]
    base[mask] = base[mask]*(1-a)+a*np.array([255,195,157])
    return alpha


def pad_uv_gutters(image, occupied, pixels=4):
    from scipy.ndimage import distance_transform_edt
    dist, nearest = distance_transform_edt(~occupied, return_indices=True)
    out = image.copy()
    empty = (~occupied)&(dist<=pixels)
    out[empty] = image[tuple(nearest[:,empty])]
    return out
