"""Render a four-view review of an AETHRYX modular avatar GLB."""

import argparse
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
import pyvista as pv
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aethryx_rendering import orthographic_camera


def render_review(source, output, *, toon=False, front_z=1, audit=False, quarter=False,
                  appearance="materials", framing_bounds=None, show_labels=True):
    scene = trimesh.load(source, force="scene", process=False)
    bounds = np.asarray(scene.bounds)
    camera_bounds = bounds if framing_bounds is None else framing_bounds
    center = bounds.mean(axis=0)
    height = scene.extents[1]
    closeup = center + [0, .377 * height, 0]
    cameras = (
        ("Frontal", None, [0, 0, front_z], None),
        ("Lateral", None, [front_z, 0, 0], None),
        ("Posterior", None, [0, 0, -front_z], None),
        ("Rostro", closeup + [0, .018 * height, 0], [0, 0, front_z], .134),
    )
    if quarter:
        cameras += (("Tres cuartos izquierdo", None, [front_z, 0, front_z], None),
                    ("Tres cuartos derecho", None, [-front_z, 0, front_z], None))
    if audit:
        vertices = np.concatenate([
            trimesh.transform_points(scene.geometry[scene.graph[node][1]].vertices, scene.graph[node][0])
            for node in scene.graph.nodes_geometry
        ])
        middle = vertices[(vertices[:, 1] >= bounds[0, 1] + .40 * height)
                          & (vertices[:, 1] <= bounds[0, 1] + .82 * height)]
        extremities = []
        if len(middle):
            for sign in (-1, 1):
                rank = middle[:, 0] * sign
                tip = middle[rank >= np.quantile(rank, .98)].mean(axis=0)
                extremities.append(("Extremo " + ("-X" if sign == -1 else "+X"),
                                    tip, [0, 0, front_z], .125))
        cameras += (("Lateral opuesto", None, [-front_z, 0, 0], None), *extremities)
    size = (430, 540)
    board = Image.new("RGB", (2 * size[0], ((len(cameras) + 1) // 2) * size[1]), "#121621")
    for index, (label, target, direction, scale) in enumerate(cameras):
        plotter = pv.Plotter(off_screen=True, window_size=size)
        try:
            plotter.set_background("#121621")
            palette = ("#8ed3ee", "#f2a1b5", "#f8cc82", "#a9d8a4", "#bdacf4", "#eb9d7d")
            for part_index, node in enumerate(sorted(scene.graph.nodes_geometry)):
                transform, geometry = scene.graph[node]
                mesh = scene.geometry[geometry].copy()
                mesh.apply_transform(transform)
                poly = pv.PolyData(mesh.vertices, np.column_stack((np.full(len(mesh.faces), 3), mesh.faces)))
                material = getattr(mesh.visual, "material", None)
                texture = getattr(material, "baseColorTexture", None)
                if appearance == "geometry":
                    plotter.add_mesh(poly, color="#c6d4df", show_edges=True, edge_color="#3e4b5a")
                elif appearance == "components":
                    plotter.add_mesh(poly, color=palette[part_index % len(palette)])
                elif texture is not None and getattr(mesh.visual, "uv", None) is not None:
                    poly.active_texture_coordinates = mesh.visual.uv
                    plotter.add_mesh(poly, texture=pv.numpy_to_texture(np.asarray(texture.convert("RGB"))),
                                     smooth_shading=True)
                elif mesh.visual.kind == "vertex":
                    poly.point_data["vertex_rgb"] = mesh.visual.vertex_colors[:, :3]
                    plotter.add_mesh(poly, scalars="vertex_rgb", rgb=True, smooth_shading=True)
                else:
                    factor = getattr(material, "baseColorFactor", None)
                    color = tuple(factor[:3] / 255) if factor is not None else "#c6d4df"
                    if toon and factor is not None:
                        light = np.array([-.32, .64, .70])
                        power = mesh.vertex_normals @ (light / np.linalg.norm(light))
                        def smooth(edge):
                            blend = np.clip((power - edge + .075) / .15, 0, 1)
                            return blend**2 * (3 - 2 * blend)
                        bands = .64 + .19 * smooth(.13) + .17 * smooth(.55)
                        poly.point_data["toon_rgb"] = np.rint(bands[:, None] * factor[:3]).astype(np.uint8)
                        plotter.add_mesh(poly, scalars="toon_rgb", rgb=True, lighting=False)
                    else:
                        plotter.add_mesh(poly, color=color, smooth_shading=True)
            plotter.enable_parallel_projection()
            if target is None:
                position, focal_point, up, fitted_scale = orthographic_camera(
                    camera_bounds, direction, (0, 1, 0), size,
                )
                plotter.camera_position = (position, focal_point, up)
                plotter.camera.parallel_scale = fitted_scale
            else:
                plotter.camera_position = (
                    target + np.asarray(direction) * height * 3, target, (0, 1, 0),
                )
                plotter.camera.parallel_scale = scale * height
            plotter.reset_camera_clipping_range()
            pixels = plotter.screenshot(return_img=True)
        finally:
            plotter.close()
        offset = (index % 2 * size[0], index // 2 * size[1])
        board.paste(Image.fromarray(pixels[:, :, :3]), offset)
        if show_labels:
            ImageDraw.Draw(board).text((offset[0] + 14, offset[1] + 12), label, fill="#00D9FF")
    path = Path(output)
    if path.suffix.lower() != ".png":
        raise ValueError("La revisión se guarda en PNG.")
    with path.open("xb") as stream:
        board.save(stream, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("output")
    parser.add_argument("--toon", action="store_true")
    parser.add_argument("--front-z", type=int, choices=(-1, 1), default=1)
    parser.add_argument("--audit", action="store_true", help="Add the opposite side and both lateral extremities.")
    parser.add_argument("--quarter", action="store_true", help="Add both three-quarter views.")
    parser.add_argument("--appearance", choices=("materials", "geometry", "components"), default="materials")
    args = parser.parse_args()
    render_review(args.scene, args.output, toon=args.toon, front_z=args.front_z, audit=args.audit,
                  quarter=args.quarter, appearance=args.appearance)
