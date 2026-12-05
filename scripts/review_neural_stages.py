"""Build a comparison sheet from existing reference, synthesis and mesh captures."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


def comparison(paths, output):
    captions = ("Referencia", "Segmentacion", "Sintesis frontal", "GLB nativo",
                "GLB suavizado", "Copia OneClick")
    panel = (430, 590)
    board = Image.new("RGB", (panel[0] * 3, panel[1] * 2), "#121621")
    draw = ImageDraw.Draw(board)
    for index, (path, caption) in enumerate(zip(paths, captions)):
        with Image.open(path) as file:
            frame = ImageOps.exif_transpose(file).convert("RGBA")
        if index >= 3:
            frame = frame.crop((0, 0, frame.width // 2, frame.height // 2))
        frame.thumbnail((panel[0] - 16, panel[1] - 36), Image.Resampling.LANCZOS)
        x, y = (index % 3) * panel[0], (index // 3) * panel[1]
        draw.text((x + 12, y + 10), caption, fill="white")
        board.paste(frame, (x + (panel[0] - frame.width) // 2, y + 30), frame)
    with Path(output).open("xb") as stream:
        board.save(stream, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs=6, metavar="PNG")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    comparison(args.images, args.output)
