"""Write a local Forge runtime inventory without bundling the development environment."""

import argparse
from hashlib import sha256
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import re


def runtime_inventory(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-.][a-zA-Z0-9]+)*", version):
        raise ValueError("Use an explicit product version such as 0.1.0-prealpha.1.")
    packages = []
    for dist in distributions():
        meta = dist.metadata
        license_name = meta.get("License-Expression") or meta.get("License")
        packages.append({
            "name": meta["Name"],
            "version": dist.version,
            "license": license_name if license_name and "\n" not in license_name else None,
            "license_classifiers": sorted(value for value in meta.get_all("Classifier", [])
                                          if value.startswith("License ::")),
        })
    return {
        "schema": 1,
        "product_version": version,
        "runtime": {"python": platform.python_version(), "architecture": platform.machine()},
        "packages": sorted(packages, key=lambda package: package["name"].casefold()),
        "layout": {
            "application": "{install}/AETHRYXStudio.exe",
            "runtime": "{install}/_internal",
            "optional_resources": "{localappdata}/AETHRYXStudio/Resources",
            "models": "{localappdata}/AETHRYXStudio/Models",
            "projects": "{user-selected}",
            "cache": "{localappdata}/AETHRYXStudio/Cache",
            "settings": "{localappdata}/AETHRYXStudio",
            "logs": "{localappdata}/AETHRYXStudio/Logs",
        },
        "redistribution_review": "pending",
    }


def payload_inventory(root):
    root = root.resolve(strict=True)
    if not (root / "AETHRYXStudio.exe").is_file() or not (root / "_internal").is_dir():
        raise ValueError("Expected an AETHRYX Studio onedir payload.")
    excluded = {"models", "pretrained_weights", "user_images", "secrets", "credentials",
                "external", ".git", ".venv", "cache"}
    records = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        public_ca_bundle = relative.as_posix() in {
            "_internal/certifi/cacert.pem",
            "_internal/worker-python/Lib/site-packages/pip/_vendor/certifi/cacert.pem",
        }
        parts = relative.parts
        for source in (
            ("_internal", "triposg", "models"),
            ("_internal", "worker-code", "triposg", "models"),
            ("_internal", "worker-python", "Lib", "site-packages", "pip", "_internal", "models"),
        ):
            if parts[:len(source)] == source:
                parts = parts[len(source):]
                break
        restricted = path.suffix.lower() in {".onnx", ".pth", ".pt", ".safetensors",
                                               ".aeth", ".pem", ".key"} and not public_ca_bundle
        if (path.is_symlink() or excluded.intersection(part.casefold() for part in parts)
                or restricted
                or path.name.lower().startswith(".env")):
            raise ValueError(f"Unexpected payload entry: {relative.as_posix()}")
        if not path.is_file():
            continue
        digest = sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        records.append({"path": relative.as_posix(), "bytes": path.stat().st_size,
                        "sha256": digest.hexdigest()})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--payload", type=Path)
    parser.add_argument("--commit")
    args = parser.parse_args()
    try:
        payload = runtime_inventory(args.version)
        if args.payload:
            if not args.commit or not re.fullmatch(r"[0-9a-f]{40}", args.commit):
                raise ValueError("A payload requires the full source commit.")
            payload.pop("packages")
            payload["commit"] = args.commit
            payload["files"] = payload_inventory(args.payload)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
