"""Review a nonrigid landmark adjustment on an unrigged GLB carrier."""

import argparse
import json
from pathlib import Path

from aethryx_modular_alignment import save_hybrid_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carrier", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("landmarks", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--localized", action="store_true",
                        help="Fade residual deformation outside the landmark region.")
    args = parser.parse_args()
    report = save_hybrid_review(args.carrier, args.target, args.landmarks, args.report, args.output,
                                localized=args.localized)
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(bool(report["blockers"]))


if __name__ == "__main__":
    raise SystemExit(main())
