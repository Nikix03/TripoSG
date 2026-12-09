"""Render comparable front, side and back panels for local avatar candidates."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageOps

if __package__:
    from .render_genesis_avatar import render_review
else:
    from render_genesis_avatar import render_review
from aethryx_nightfall import fingerprint


PANEL_SIZE = (258, 324)


def compose_comparison(rows, output):
    """Accept the standard review board layout and optional original crop per row."""
    board = Image.new("RGB", (4 * PANEL_SIZE[0], len(rows) * (PANEL_SIZE[1] + 24)), "#121621")
    draw = ImageDraw.Draw(board)
    for index, (label, review, reference) in enumerate(rows):
        top = index * (PANEL_SIZE[1] + 24)
        draw.text((10, top + 5), label, fill="white")
        with Image.open(review) as render:
            if render.width != 860 or render.height < 1080:
                raise ValueError("Expected a standard 430×540 review panel grid.")
            panels = [render.crop(bounds) for bounds in (
                (0, 0, 430, 540), (430, 0, 860, 540), (0, 540, 430, 1080),
            )]
        for column, panel in enumerate(panels, 1):
            board.paste(panel.resize(PANEL_SIZE, Image.Resampling.LANCZOS),
                        (column * PANEL_SIZE[0], top + 24))
        if reference is not None:
            with Image.open(reference) as image:
                image = ImageOps.contain(image.convert("RGBA"), PANEL_SIZE)
            board.paste(image, ((PANEL_SIZE[0] - image.width) // 2,
                                top + 24 + (PANEL_SIZE[1] - image.height) // 2), image)
    with output.open("xb") as stream:
        board.save(stream, format="PNG")


def projection_deltas(reference, candidate):
    """Measure screen-space silhouette and RGB deltas in the standard lighting."""
    panels = {"front": (0, 0), "side": (430, 0), "back": (0, 540)}
    background = (18, 22, 33)
    with Image.open(reference) as original, Image.open(candidate) as variant:
        before, after = (np.asarray(image.convert("RGB")).astype(np.int16) for image in (original, variant))
    result = {}
    for name, (x, y) in panels.items():
        window = np.s_[y:y+540, x:x+430]
        a, b = before[window], after[window]
        source = np.any(a != background, axis=2)
        target = np.any(b != background, axis=2)
        common, union = source & target, source | target
        result[name] = {"silhouette_iou": float(common.sum() / union.sum()) if union.any() else None,
                        "rgb_mae_overlap": float(np.abs(a[common] - b[common]).mean()) if common.any() else None}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New local output directory.")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--candidate", nargs=3, action="append", required=True, metavar=("LABEL", "GLB", "FRONT_Z"))
    parser.add_argument("--measure-render-delta", action="store_true", help="For variants of the same mesh framing.")
    args = parser.parse_args()
    specs = [(label, Path(path), int(front)) for label, path, front in args.candidate]
    if any(front not in {-1, 1} for _, _, front in specs):
        parser.error("The candidate front axis must be 1 or -1.")
    framing_bounds = None
    if args.measure_render_delta:
        if len({front for _, _, front in specs}) != 1:
            parser.error("Screen-space deltas require the same front axis for every variant.")
        bounds = np.asarray([
            trimesh.load(source, force="scene", process=False).bounds for _, source, _ in specs
        ])
        framing_bounds = np.stack((bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)))
    args.output.mkdir()
    rows, metadata = [], []
    for index, (label, source, front) in enumerate(specs):
        review = args.output / f"review-{index:02}.png"
        render_review(source, review, front_z=front, framing_bounds=framing_bounds,
                      show_labels=not args.measure_render_delta)
        rows.append((label, review, args.reference))
        metadata.append({"label": label, "mesh_sha256": fingerprint(source), "front_z": front,
                         "review": review.name})
    compose_comparison(rows, args.output / "comparison.png")
    report = {"candidates": metadata,
              "reference_sha256": fingerprint(args.reference) if args.reference else None}
    if args.measure_render_delta:
        report["shared_world_bounds"] = framing_bounds.tolist()
        report["screen_space_deltas_from_first"] = [
            {"label": label, "views": projection_deltas(rows[0][1], review)}
            for label, review, _ in rows[1:]
        ]
    with (args.output / "provenance.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    main()
