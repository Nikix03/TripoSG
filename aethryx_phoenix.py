"""Verify and stage a Phoenix release before any installer is executed."""

import argparse
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4
from zipfile import ZipFile


REPOSITORY = "Nikix03/TripoSG"
CHANNELS = {"prealpha": 0, "alpha": 1, "beta": 2, "stable": 3}
METADATA_LIMIT = 1024 * 1024
VERSION_PATTERN = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(prealpha|alpha|beta)\.(0|[1-9][0-9]*))?"


def _version(value):
    match = re.fullmatch(VERSION_PATTERN, value)
    if match is None:
        raise ValueError("Versión de Phoenix inválida.")
    major, minor, patch, channel, number = match.groups()
    return (int(major), int(minor), int(patch), CHANNELS[channel or "stable"], int(number or 0))


def _asset_url(url):
    parts = urlsplit(url)
    prefix = f"/{REPOSITORY}/releases/download/"
    return (parts.scheme == "https" and parts.netloc == "github.com"
            and parts.path.startswith(prefix) and not parts.query and not parts.fragment
            and bool(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", parts.path[len(prefix):])))


class _ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != "https" or parts.netloc not in {
            "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        }:
            raise ValueError("Redirección fuera de los servidores oficiales de releases.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_asset(url):
    if not _asset_url(url):
        raise ValueError("Phoenix solo acepta assets de GitHub Releases del proyecto.")
    return build_opener(_ReleaseRedirect()).open(
        Request(url, headers={"User-Agent": "AETHRYX-Phoenix"}), timeout=30)


def github_releases():
    url = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30"
    with build_opener(_ReleaseRedirect()).open(
        Request(url, headers={"User-Agent": "AETHRYX-Phoenix", "Accept": "application/vnd.github+json"}),
        timeout=15,
    ) as response:
        payload = response.read(4 * METADATA_LIMIT + 1)
    if len(payload) > 4 * METADATA_LIMIT:
        raise ValueError("Catálogo de releases demasiado grande.")
    return [release for release in json.loads(payload) if not release.get("draft")]


def verify_rsa_signature(document, signature, public_key):
    """Use Windows .NET crypto with an independently provisioned RSA public key."""
    modulus = base64.b64decode(public_key["modulus"], validate=True)
    exponent = base64.b64decode(public_key["exponent"], validate=True)
    if len(modulus) < 256 or exponent != b"\x01\x00\x01" or len(signature) != len(modulus):
        return False
    script = """
$ErrorActionPreference = 'Stop'
$data = [Console]::In.ReadToEnd() | ConvertFrom-Json
$parameters = New-Object System.Security.Cryptography.RSAParameters
$parameters.Modulus = [Convert]::FromBase64String($data.modulus)
$parameters.Exponent = [Convert]::FromBase64String($data.exponent)
$rsa = [System.Security.Cryptography.RSA]::Create()
try {
    $rsa.ImportParameters($parameters)
    $ok = $rsa.VerifyData([Convert]::FromBase64String($data.document),
        [Convert]::FromBase64String($data.signature),
        [System.Security.Cryptography.HashAlgorithmName]::SHA256,
        [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
    if ($ok) { exit 0 }
    exit 1
} finally { $rsa.Dispose() }
"""
    shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    data = {k: public_key[k] for k in ("modulus", "exponent")}
    data.update(document=base64.b64encode(document).decode(), signature=base64.b64encode(signature).decode())
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                            input=json.dumps(data), capture_output=True, text=True, timeout=15,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.returncode == 0


def verified_release(document, signature, public_key, *, installed, channel, windows_build, now=None,
                     verify=verify_rsa_signature):
    if len(document) > METADATA_LIMIT or len(signature) > 1024 or not verify(document, signature, public_key):
        raise ValueError("Firma del manifiesto inválida.")
    item = json.loads(document)
    if not isinstance(item, dict) or item.get("schema") != 1:
        raise ValueError("Formato del manifiesto inválido.")
    version, previous = _version(item["version"]), _version(installed)
    if (channel not in CHANNELS or item["channel"] not in CHANNELS
            or version[3] != CHANNELS[item["channel"]] or version[3] < CHANNELS[channel]
            or version <= previous):
        raise ValueError("Canal o versión incompatibles.")
    expiry = datetime.fromisoformat(item["expires"])
    if expiry.utcoffset() is None or expiry <= (now or datetime.now(timezone.utc)):
        raise ValueError("El manifiesto venció.")
    if (item["platform"] != "windows-x64" or type(item["min_windows_build"]) is not int
            or not 0 < item["min_windows_build"] <= windows_build or not _asset_url(item["url"])
            or not urlsplit(item["url"]).path.split("/")[-2] in {item["version"], "v" + item["version"]}
            or type(item["size"]) is not int or item["size"] <= 0
            or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
        raise ValueError("Paquete incompatible o incompleto.")
    return item


def stage_release(document, signature, public_key, directory, *, installed, channel, windows_build,
                  opener=_open_asset, verify=verify_rsa_signature):
    item = verified_release(document, signature, public_key, installed=installed, channel=channel,
                            windows_build=windows_build, verify=verify)
    directory = Path(directory).resolve(strict=True)
    if shutil.disk_usage(directory).free < item["size"]:
        raise OSError("Espacio insuficiente para descargar la actualización.")
    digest, size, completed = hashlib.sha256(), 0, False
    with NamedTemporaryFile(dir=directory, prefix="phoenix-", suffix=".download", delete=False) as target:
        path = Path(target.name)
        try:
            with opener(item["url"]) as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    size += len(block)
                    if size > item["size"]:
                        raise ValueError("La descarga excede el tamaño firmado.")
                    digest.update(block)
                    target.write(block)
            if size != item["size"] or not hmac.compare_digest(digest.hexdigest(), item["sha256"]):
                raise ValueError("La descarga está incompleta o su SHA-256 difiere del manifiesto.")
            completed = True
        finally:
            if not completed:
                target.close()
                path.unlink(missing_ok=True)
    return path


def _digest(source, target=None):
    digest = hashlib.sha256()
    for block in iter(lambda: source.read(1024 * 1024), b""):
        digest.update(block)
        if target is not None:
            target.write(block)
    return digest.hexdigest()


@contextmanager
def _transaction_lock(root):
    # Never unlink the lock file. The kernel releases its lock on process exit.
    with (root / ".transaction.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _archive_files(bundle, target):
    paths = {}
    directories = {}
    result = []
    for entry in bundle.infolist():
        parts = entry.filename.rstrip("/").split("/")
        if (entry.orig_filename != entry.filename
                or stat.S_ISLNK(entry.external_attr >> 16)
                or entry.external_attr & 0x400
                or not all(re.fullmatch(r"[A-Za-z0-9_. -]+", part)
                           and not part.endswith((" ", ".")) and not _reserved_name(part)
                           for part in parts)
                or len(str(target.joinpath(*parts))) > 240):
            raise ValueError("El ZIP contiene una ruta inválida, redirigida o demasiado larga.")
        key = entry.filename.rstrip("/").casefold()
        if key in paths:
            raise ValueError("El ZIP contiene nombres duplicados.")
        paths[key] = entry.is_dir()
        folder_count = len(parts) if entry.is_dir() else len(parts) - 1
        for i in range(1, folder_count + 1):
            folder = "/".join(parts[:i])
            if directories.setdefault(folder.casefold(), folder) != folder:
                raise ValueError("El ZIP contiene nombres de carpetas incompatibles.")
        if not entry.is_dir():
            result.append((entry, target.joinpath(*parts)))
    if any(not is_dir and key in directories for key, is_dir in paths.items()):
        raise ValueError("El ZIP reutiliza el nombre de un archivo como carpeta.")
    return result


def _recover_transaction(root):
    journal = root / ".pending.json"
    if not journal.exists():
        return
    pending = json.loads(journal.read_text(encoding="utf-8"))["directory"]
    version, _, identifier = pending.rpartition("-")
    _version(version)
    if not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise ValueError("Registro de staging inválido.")
    target = root / pending
    if pending not in _activation_state(root)["directories"].values() and target.exists():
        if target.resolve() != target or not target.is_dir():
            raise ValueError("No se puede recuperar un staging redirigido.")
        shutil.rmtree(target)
    journal.unlink()


def recover_activation(store):
    root = Path(store).resolve(strict=True)
    with _transaction_lock(root):
        _recover_transaction(root)


def activate_archive(archive, document, signature, public_key, store, *, installed, channel, windows_build,
                     smoke, verify=verify_rsa_signature):
    """Activate an authenticated onedir ZIP alongside the current installation."""
    from aethryx_generation import save_engine_settings

    root = Path(store).resolve(strict=True)
    with _transaction_lock(root):
        _recover_transaction(root)
        return _activate_archive(archive, document, signature, public_key, root, installed=installed,
                                 channel=channel, windows_build=windows_build, smoke=smoke, verify=verify,
                                 save=save_engine_settings)


def _activate_archive(archive, document, signature, public_key, root, *, installed, channel,
                      windows_build, smoke, verify, save):
    try:
        state = _activation_state(root)
        highest = max([installed, *(entry["version"] for entry in state["history"])], key=_version)
        item = verified_release(document, signature, public_key, installed=highest, channel=channel,
                                windows_build=windows_build, verify=verify)
        if (not urlsplit(item["url"]).path.endswith(".zip")
                or type(item.get("unpacked_size")) is not int or item["unpacked_size"] <= 0):
            raise ValueError("Se requiere un ZIP firmado con tamaño descomprimido.")
        if shutil.disk_usage(root).free < item["unpacked_size"]:
            raise OSError("Espacio insuficiente para preparar la instalación.")
        contents = {}
        with Path(archive).open("rb") as source:
            if (os.fstat(source.fileno()).st_size != item["size"]
                    or not hmac.compare_digest(_digest(source), item["sha256"])):
                raise ValueError("El ZIP verificado cambió.")
            source.seek(0)
            with ZipFile(source) as bundle:
                target = root / (item["version"] + "-" + uuid4().hex)
                files = _archive_files(bundle, target)
                if sum(entry.file_size for entry, _ in files) != item["unpacked_size"]:
                    raise ValueError("El tamaño descomprimido difiere del firmado.")
                save(root / ".pending.json", {"directory": target.name})
                target.mkdir()
                for entry, output in files:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(entry) as payload, output.open("xb") as file:
                        contents[entry.filename] = _digest(payload, file)
        if contents != item.get("files"):
            raise ValueError("El inventario extraído difiere del manifiesto firmado.")
        executable = target / "AETHRYXStudio.exe"
        if not executable.is_file() or not smoke(executable):
            raise RuntimeError("La instalación en paralelo no superó el diagnóstico.")
        state["previous"] = state.get("active")
        state["active"] = item["version"]
        state["directories"][item["version"]] = target.name
        state.setdefault("evidence", {})[item["version"]] = {
            "manifest": base64.b64encode(document).decode("ascii"),
            "signature": base64.b64encode(signature).decode("ascii"),
        }
        state["history"].append({"version": item["version"], "operation": "activate",
                                 "sha256": item["sha256"], "utc": datetime.now(timezone.utc).isoformat()})
        save(root / "versions.json", state)
        return executable
    finally:
        # Also consult the durable active pointer if the commit succeeded but
        # the process was interrupted before leaving the transaction.
        _recover_transaction(root)


def _reserved_name(part):
    return bool(re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", part.split(".")[0], re.I))


def _activation_state(root):
    try:
        return json.loads((root / "versions.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"active": None, "previous": None, "history": [], "directories": {}, "contents": {}}


def active_installation(store):
    root = Path(store).resolve()
    state = _activation_state(root)
    version = state.get("active")
    if version is None:
        return None
    _version(version)
    directory = state["directories"][version]
    if not re.fullmatch(re.escape(version) + r"-[A-Za-z0-9_]+", directory):
        raise ValueError("Ubicación de la versión activa inválida.")
    executable = root / directory / "AETHRYXStudio.exe"
    if executable.resolve() != executable or not executable.is_file():
        raise ValueError("La instalación activa no está disponible.")
    return version, executable


def rollback_activation(store, *, smoke, public_key, verify=verify_rsa_signature):
    """Select the preceding verified installation without altering its files."""
    from aethryx_generation import save_engine_settings

    root = Path(store).resolve(strict=True)
    with _transaction_lock(root):
        _recover_transaction(root)
        state = _activation_state(root)
        previous = state.get("previous")
        if previous is None:
            raise ValueError("No hay una instalación previa verificada.")
        _version(previous)
        directory = state["directories"][previous]
        if not re.fullmatch(re.escape(previous) + r"-[A-Za-z0-9_]+", directory):
            raise ValueError("Ubicación de la versión previa inválida.")
        previous_root = root / directory
        if previous_root.resolve() != previous_root:
            raise ValueError("La ubicación de rollback fue redirigida.")
        proof = state.get("evidence", {}).get(previous)
        if proof is None:
            raise ValueError("La versión previa carece de inventario firmado.")
        raw = base64.b64decode(proof["manifest"], validate=True)
        signature = base64.b64decode(proof["signature"], validate=True)
        if len(raw) > METADATA_LIMIT or len(signature) > 1024 or not verify(raw, signature, public_key):
            raise ValueError("Firma inválida en la versión previa.")
        manifest = json.loads(raw)
        if manifest["version"] != previous or not isinstance(manifest.get("files"), dict):
            raise ValueError("Inventario firmado de rollback inválido.")
        expected = manifest["files"]
        files = {path.relative_to(previous_root).as_posix(): path
                 for path in previous_root.rglob("*") if path.is_file()}
        if files.keys() != expected.keys():
            raise ValueError("Cambió el inventario de la instalación previa.")
        for name, path in files.items():
            if path.resolve() != path:
                raise ValueError("La instalación previa contiene archivos redirigidos.")
            with path.open("rb") as file:
                if not hmac.compare_digest(_digest(file), expected[name]):
                    raise ValueError("La instalación previa cambió.")
        executable = previous_root / "AETHRYXStudio.exe"
        if not executable.is_file() or not smoke(executable):
            raise RuntimeError("La instalación previa no superó el diagnóstico.")
        state["active"], state["previous"] = previous, state["active"]
        state["history"].append({"version": previous, "operation": "rollback",
                                 "utc": datetime.now(timezone.utc).isoformat()})
        save_engine_settings(root / "versions.json", state)
        return executable
def _studio_smoke(executable):
    with TemporaryDirectory(prefix="aethryx-update-") as data:
        result = subprocess.run(
            [str(executable), "--smoke-test"], cwd=executable.parent,
            env=dict(os.environ, AETHRYX_DATA_DIR=data), timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return result.returncode == 0


def main():
    from studio_metadata import PRODUCT_VERSION

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="Consultar el catálogo público de releases.")
    stage = commands.add_parser("stage", help="Descargar un release con un manifiesto ya firmado.")
    apply = commands.add_parser("apply", help="Verificar y activar un ZIP local en paralelo.")
    rollback = commands.add_parser("rollback", help="Volver a la versión previa verificada.")
    for command in (stage, apply):
        command.add_argument("--manifest", type=Path, required=True)
        command.add_argument("--signature", type=Path, required=True)
        command.add_argument("--trusted-key", type=Path, required=True)
        command.add_argument("--channel", choices=CHANNELS, default="prealpha")
    for command in (stage, apply, rollback):
        command.add_argument("--directory", type=Path, required=True)
    apply.add_argument("--archive", type=Path, required=True)
    rollback.add_argument("--trusted-key", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "list":
            for release in github_releases():
                print(json.dumps({"tag": release["tag_name"], "notes": release.get("body"),
                                  "prerelease": release.get("prerelease")}, ensure_ascii=False))
            return
        if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
            raise ValueError("El paquete actual requiere Windows x64.")
        if args.command == "rollback":
            with args.trusted_key.open("rb") as file:
                key = json.loads(file.read(8192))
            print(rollback_activation(args.directory, smoke=_studio_smoke, public_key=key))
            return
        with args.manifest.open("rb") as manifest, args.signature.open("rb") as signature:
            document = manifest.read(METADATA_LIMIT + 1)
            signed = signature.read(1025)
        with args.trusted_key.open("rb") as file:
            key = json.loads(file.read(8192))
        policy = {"installed": PRODUCT_VERSION, "channel": args.channel,
                  "windows_build": sys.getwindowsversion().build}
        if args.command == "stage":
            print(stage_release(document, signed, key, args.directory, **policy))
        else:
            print(activate_archive(args.archive, document, signed, key, args.directory,
                                   smoke=_studio_smoke, **policy))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
