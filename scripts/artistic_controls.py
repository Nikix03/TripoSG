"""Reversible, coordinated shape keys for an existing Blender asset.

Positions are local mesh coordinates, in the original vertex order. The caller
owns the anatomical correspondence and chooses which objects share a control.
"""
import json
import numpy as np


def control(owner, name, default, maximum=1.0, description=""):
    if name in owner:
        raise ValueError(f"El control ya existe: {name}")
    if not 0 <= default <= maximum:
        raise ValueError("El valor inicial queda fuera del intervalo.")
    owner[name] = default
    owner.id_properties_ui(name).update(min=type(default)(0), max=type(default)(maximum),
                                         description=description, default=default)


def drive(socket_owner, field, controller, channel, *, selector=None, variant=None):
    """Bind a scalar to a property, optionally gated by a preset selector."""
    if variant is not None and not selector:
        raise ValueError("Se necesita un selector de variante.")
    bindings = {"amount": channel}
    if selector:
        bindings["choice"] = selector
    if not all(key in controller for key in bindings.values()):
        raise KeyError("Falta un control en el objeto de ajustes.")
    curve = socket_owner.driver_add(field)
    driver = curve.driver
    driver.type = "SCRIPTED"
    for var_name, key in bindings.items():
        variable = driver.variables.new()
        variable.name = var_name
        variable.type = "SINGLE_PROP"
        variable.targets[0].id = controller
        variable.targets[0].data_path = "[" + json.dumps(key, ensure_ascii=False) + "]"
    expression = "amount"
    if variant is not None:
        expression += f" * max(0, 1 - abs(choice - {int(variant)}))"
    elif selector:
        expression += " * min(1, max(0, choice))"
    driver.expression = expression
    return curve


def positions(obj):
    coords = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", coords.ravel())
    return coords.astype(float)


def add_target(obj, name, coords, controller, channel, *, selector=None, variant=None):
    coords = np.ascontiguousarray(coords, dtype=np.float32)
    if coords.shape != (len(obj.data.vertices), 3) or not np.isfinite(coords).all():
        raise ValueError("Cada vértice requiere una posición local finita.")
    keys = obj.data.shape_keys
    if obj.data.users != 1:
        raise ValueError("Usa una copia individual de la malla antes de añadir controles.")
    if keys and (not keys.use_relative or name in keys.key_blocks):
        raise ValueError("Se necesitan claves relativas y un nombre nuevo.")
    if not keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    target = obj.shape_key_add(name=name, from_mix=False)
    try:
        target.data.foreach_set("co", coords.ravel())
        drive(target, "value", controller, channel, selector=selector, variant=variant)
    except Exception:
        obj.shape_key_remove(target)
        raise
    return target


def fit_tube(coords, ring_size, surface, clearance, *, passes=3):
    """Translate complete rings of an open sweep out of a nearby oriented BVH.

    Both inputs must be in the same space. Use only near a reviewed surface.
    The test samples vertices, so validate faces and animated poses separately.
    """
    from mathutils import Vector

    rings = np.array(coords, dtype=float, copy=True)
    if (rings.ndim != 2 or rings.shape[1] != 3 or not np.isfinite(rings).all()
            or ring_size < 3 or len(rings) < ring_size or len(rings) % ring_size
            or not np.isfinite(clearance) or clearance < 0 or passes < 1):
        raise ValueError("Revisa la secuencia de anillos y la distancia de separación.")
    rings = rings.reshape(-1, ring_size, 3)
    for iteration in range(passes):
        correction = np.zeros((len(rings), 3))
        for index, ring in enumerate(rings):
            largest = 0.0
            for point in ring:
                p = Vector(point)
                hit, normal, _, _ = surface.find_nearest(p)
                if hit is None:
                    raise ValueError("La superficie de contacto no contiene caras.")
                depth = clearance - (p - hit).dot(normal)
                if depth > largest:
                    correction[index] = normal * depth
                    largest = depth
        if not np.any(correction):
            break
        smooth = correction.copy()
        smooth[1:-1] = (.25*correction[:-2] + .5*correction[1:-1] + .25*correction[2:])
        if iteration != passes - 1:
            rings += smooth[:, None, :]
        else:
            rings += correction[:, None, :]
    return rings.reshape(-1, 3)


def preset(owner, channels):
    """Capture named, bounded scalar properties without embedding scene paths."""
    return {"version": 2, "channels": {key: owner[key] for key in channels}}


def apply_preset(owner, data, channels):
    """Validate the entire patch before touching any Blender property."""
    import math
    values = data.get("channels")
    if data.get("version") != 2 or not isinstance(values, dict) or not values:
        raise ValueError("Preset inválido")
    for key, value in values.items():
        if key not in channels or key not in owner:
            raise KeyError(key)
        bounds = owner.id_properties_ui(key).as_dict()
        if (type(value) is not type(owner[key]) or type(value) not in (int, float)
                or not math.isfinite(value) or not bounds["min"] <= value <= bounds["max"]):
            raise ValueError(key)
    for key, value in values.items():
        owner[key] = value
    owner.update_tag()
