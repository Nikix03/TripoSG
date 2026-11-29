"""Verify and stage a Phoenix release before any installer is executed."""

import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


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
