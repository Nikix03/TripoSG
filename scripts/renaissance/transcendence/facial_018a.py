"""018A: reversible facial silhouette experiments on the 017 master."""

import bpy
import numpy as np
import sys
from pathlib import Path

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

if output == source or output.exists():
    raise RuntimeError("Refusing to overwrite a master")

scene = bpy.context.scene
ctrl = bpy.data.objects.get("00 | ANIME HD")

if ctrl is None:
    raise RuntimeError("017 artistic controller missing")

heads = [
    o for o in scene.objects
    if o.type == "MESH" and o.name.startswith("Head")
]

if len(heads) != 1:
    raise RuntimeError(
        f"Expected one head mesh, found {len(heads)}"
    )

head = heads[0]

if head.data.shape_keys is None:
    raise RuntimeError("Original facial shape keys missing")

keys = head.data.shape_keys.key_blocks

for name in ("HD Rostro A", "HD Rostro B", "HD Rostro C"):
    if name not in keys:
        raise RuntimeError(f"Missing original key: {name}")

ctrl["Variante"] = 3
ctrl["Rostro"] = 1.0
ctrl["Parpadeo"] = 0.0
ctrl.update_tag()
bpy.context.view_layer.update()

graph = bpy.context.evaluated_depsgraph_get()
evaluated = head.evaluated_get(graph)
mesh = evaluated.to_mesh()

try:
    count = len(head.data.vertices)

    if len(mesh.vertices) != count:
        raise RuntimeError(
            "Evaluated topology differs from the base. "
            "Manual mapping required."
        )

    coords = np.empty((count, 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", coords.ravel())
finally:
    evaluated.to_mesh_clear()

if not np.isfinite(coords).all():
    raise RuntimeError("Invalid evaluated geometry")

matrix = np.array(head.matrix_world, dtype=float)
inverse = np.linalg.inv(matrix)

world = coords @ matrix[:3, :3].T + matrix[:3, 3]

x, depth, z = world.T

zmin, zmax = float(z.min()), float(z.max())
height = zmax - zmin

xmin, xmax = float(x.min()), float(x.max())
width = xmax - xmin

if height <= 0 or width <= 0:
    raise RuntimeError("Invalid head dimensions")

center = (xmin + xmax) / 2
u = (x - center) / (width / 2)
v = (z - zmin) / height

print("HEAD:", head.name)
print("VERTICES:", count)
print("WIDTH:", width)
print("HEIGHT:", height)

def gaussian(value, center, spread):
    return np.exp(-((value - center) / spread) ** 2)

# Lower-face lateral silhouette only.
# Central mouth, nose and upper orbital region are protected.
lateral = 1.0 - np.exp(-(u / 0.48) ** 4)
jaw = gaussian(v, 0.23, 0.13)
cheek = gaussian(v, 0.39, 0.11)

# Fade near the lowest boundary and above the lower face.
bottom = np.clip(v / 0.10, 0, 1)
upper = np.clip((0.53 - v) / 0.12, 0, 1)

mask = lateral * bottom * upper

basis = np.empty((count, 3), dtype=np.float32)
keys[0].data.foreach_get("co", basis.ravel())

variants = [
    ("A Soft Anime", 0.075, 0.025),
    ("B Premium Anime", 0.145, 0.045),
    ("C Divine Anime", 0.215, 0.065),
]

for index, (name, jaw_strength, cheek_strength) in enumerate(
    variants, start=1
):
    delta = np.zeros_like(world)

    delta[:, 0] = (
        -(x - center)
        * mask
        * (jaw_strength * jaw + cheek_strength * cheek)
    )

    local_delta = delta @ inverse[:3, :3].T

    target = basis + local_delta

    if not np.isfinite(target).all():
        raise RuntimeError("Invalid deformation")

    key_name = "018A " + name

    if key_name in keys:
        raise RuntimeError("Duplicate shape key")

    key = head.shape_key_add(
        name=key_name,
        from_mix=False
    )

    key.relative_key = keys[0]

    key.data.foreach_set(
        "co",
        np.ascontiguousarray(target, dtype="f").ravel()
    )

    key.slider_min = 0.0
    key.slider_max = 1.0

    driver = key.driver_add("value").driver
    driver.type = "SCRIPTED"

    variable = driver.variables.new()
    variable.name = "choice"
    variable.type = "SINGLE_PROP"
    variable.targets[0].id = ctrl
    variable.targets[0].data_path = '["Facial018"]'

    driver.expression = f"1.0 if choice == {index} else 0.0"

    displacement = np.linalg.norm(delta, axis=1)

    print(
        key_name,
        "MAX displacement mm:",
        round(float(displacement.max()) * 1000, 3)
    )

ctrl["Facial018"] = 3

ctrl.id_properties_ui("Facial018").update(
    min=0,
    max=3,
    description="0 Original, 1 Soft, 2 Premium, 3 Divine"
)

ctrl.update_tag()
bpy.context.view_layer.update()

portrait = bpy.data.objects.get("Portrait")

if portrait is not None and portrait.type == "CAMERA":
    scene.camera = portrait

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.camera = scene.camera
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"

bpy.ops.object.select_all(action="DESELECT")
ctrl.select_set(True)
bpy.context.view_layer.objects.active = ctrl

note = bpy.data.texts.new("00 LEER | Facial 018A")
note.write(
    "018A Facial Metamorphosis\n"
    "Facial018: 0 original, 1 Soft, 2 Premium, 3 Divine.\n"
    "Keep Variante=3 for the intended comparison.\n"
    "Experimental lower-face silhouette only.\n"
    "Original geometry and shape keys preserved.\n"
)

bpy.ops.wm.save_as_mainfile(filepath=str(output))

print("PASS: Original shape keys preserved")
print("PASS: Three reversible facial candidates")
print("PASS: Original master untouched")
print("OUTPUT:", output)
