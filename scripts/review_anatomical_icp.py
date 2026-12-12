"""Compare anchored regional ICP against similarity on reviewed landmarks."""

import argparse
import json
from pathlib import Path

from aethryx_modular_alignment import save_icp_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("donor", "target", "landmarks", "report"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = save_icp_review(args.donor, args.target, args.landmarks, args.report)
    print(json.dumps(result, indent=2, allow_nan=False))
    return int(bool(result["icp_blockers"]))


if __name__ == "__main__":
    raise SystemExit(main())
