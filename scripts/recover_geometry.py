"""Audit, conservatively repair, compare, and optimize an unrigged character mesh."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aethryx_geometry_recovery import (  # noqa: E402
    DEFAULT_FACE_TARGETS,
    GeometryRecoveryError,
    run_geometry_recovery,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="GLB/GLTF/mesh de entrada; nunca se modifica.")
    parser.add_argument("--output-dir", required=True, help="Carpeta local nueva para informes y candidatos.")
    parser.add_argument(
        "--targets",
        nargs="+",
        type=int,
        default=list(DEFAULT_FACE_TARGETS),
        help="Presupuestos aproximados de caras; por defecto 300000 150000 70000.",
    )
    args = parser.parse_args(argv)
    if any(target < 4 for target in args.targets):
        parser.error("Cada objetivo debe tener al menos 4 caras.")
    try:
        report = run_geometry_recovery(
            args.source,
            args.output_dir,
            targets=tuple(args.targets),
        )
    except (GeometryRecoveryError, OSError, ValueError, RuntimeError) as exc:
        print(f"Recuperación geométrica fallida: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "status": report["status"],
        "report": str(Path(args.output_dir).resolve() / "recovery-report.json"),
        "source_sha256": report["source_sha256"],
        "source_preserved": report.get("source_preserved"),
        "recovery": report.get("recovery", {}).get("status"),
        "optimization_results": [
            {
                "target_faces": item.get("target_faces"),
                "status": item["status"],
                "actual_faces": item.get("actual_faces"),
                "path": item.get("path"),
                "reason": item.get("reason"),
            }
            for item in report.get("optimization_results", [])
        ],
    }, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "available" else 1


if __name__ == "__main__":
    raise SystemExit(main())
