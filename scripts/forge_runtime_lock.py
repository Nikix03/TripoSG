"""Turn complete pip reports into a reviewed Windows worker lock and SBOM."""

import argparse
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


OFFICIAL_WHEEL_HOSTS = {"files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}


def candidate_lock(reports, runtime, python, audit=()):
    packages = {}
    known = {(item["name"].lower().replace("_", "-"), item["version"]): item
             for item in audit}
    for report in reports:
        if report["environment"]["python_full_version"] != python:
            raise ValueError("Resolve every report with the target CPython.")
        if (report["environment"]["sys_platform"] != "win32"
                or report["environment"].get("platform_machine", "").lower() not in {"amd64", "x86_64"}):
            raise ValueError("Resolve this lock on Windows x64.")
        for item in report["install"]:
            meta = item["metadata"]
            name = re.sub(r"[-_.]+", "-", meta["name"].lower())
            version = meta["version"]
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9.!+_-]*", version):
                raise ValueError("Invalid package name or version.")
            download = item["download_info"]
            url = urlsplit(download["url"])
            filename = unquote(url.path.rsplit("/", 1)[-1])
            if (url.scheme != "https" or url.netloc not in OFFICIAL_WHEEL_HOSTS
                    or url.query or url.fragment
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*\.whl", filename)):
                raise ValueError(f"Expected an official wheel for {name}.")
            digest = download.get("archive_info", {}).get("hashes", {}).get("sha256", "")
            if not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError(f"Missing SHA-256 for {name}.")
            previous_audit = known.get((name, version.split("+")[0]))
            license_text = meta.get("license")
            package = {
                "name": name, "version": version, "wheel": filename, "url": download["url"],
                "sha256": digest,
                "license": meta.get("license_expression") or (
                    license_text.strip() if license_text and len(license_text.strip()) <= 120 else None
                ),
                "license_classifiers": [x for x in meta.get("classifier", ()) if x.startswith("License ::")],
                "requires_dist": meta.get("requires_dist") or [],
                "advisories": previous_audit.get("advisories", []) if previous_audit is not None else None,
            }
            if name in packages and packages[name] != package:
                raise ValueError(f"Conflicting wheels for {name}.")
            packages[name] = package
    if not packages:
        raise ValueError("Empty runtime.")
    return {"schema": 1, "runtime": runtime, "python": python, "platform": "win-amd64",
            "packages": [packages[key] for key in sorted(packages)]}


def requirements(lock):
    return "".join(f"{p['name']}=={p['version']} --hash=sha256:{p['sha256']}\n"
                   for p in lock["packages"])


def cyclonedx(lock):
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": {"type": "application", "name": lock["runtime"],
                                   "version": lock["python"]}},
        "components": [
            {"type": "library", "name": p["name"], "version": p["version"],
             "hashes": [{"alg": "SHA-256", "content": p["sha256"]}],
             "externalReferences": [{"type": "distribution", "url": p["url"]}],
             **({"licenses": [{"license": {"name": p["license"]}}]} if p["license"] else {})}
            for p in lock["packages"]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    reports = [json.loads(path.read_text(encoding="utf-8")) for path in args.reports]
    audit = json.loads(args.audit.read_text(encoding="utf-8")) if args.audit else ()
    lock = candidate_lock(reports, args.runtime, args.python, audit)
    args.output.mkdir(parents=True)
    for name, content in (
        ("runtime-lock.json", json.dumps(lock, indent=2) + "\n"),
        ("requirements.lock", requirements(lock)),
        ("sbom.cdx.json", json.dumps(cyclonedx(lock), indent=2) + "\n"),
    ):
        with (args.output / name).open("x", encoding="utf-8", newline="\n") as file:
            file.write(content)


if __name__ == "__main__":
    main()
