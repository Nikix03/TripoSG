"""Resolve and optionally download model weights with explicit user authorization."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re

from aethryx_runtime import find_model, heavy_resources_root


_WEIGHTS = {
    "triposg": {
        "environment": "AETHRYX_TRIPOSG_WEIGHTS",
        "relative_path": Path("pretrained_weights") / "TripoSG",
        "marker": "model_index.json",
        "repository": "VAST-AI/TripoSG",
        "label": "TripoSG",
    },
    "rmbg": {
        "environment": "AETHRYX_RMBG_WEIGHTS",
        "relative_path": Path("pretrained_weights") / "RMBG-1.4",
        "marker": "config.json",
        "repository": "briaai/RMBG-1.4",
        "label": "RMBG-1.4",
    },
}


class ModelWeightsError(RuntimeError):
    """A model path is invalid, weights are missing, or an authorized download failed."""


def verify_model_manifest(root, manifest):
    """Verify a pinned local inventory without invoking a model loader or downloader."""
    root = Path(root).resolve()
    with Path(manifest).open(encoding="utf-8-sig") as stream:
        document = json.load(stream)
    files = document.get("files") if isinstance(document, dict) else None
    if not isinstance(files, dict) or not files:
        raise ValueError("El manifiesto debe declarar al menos un archivo con SHA-256.")
    results = {}
    for relative, expected in files.items():
        location = Path(relative)
        if (location.is_absolute() or location.anchor or ".." in location.parts
                or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected)):
            raise ValueError("Ruta relativa o SHA-256 inválido en el manifiesto.")
        path = (root / location).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Un archivo del manifiesto apunta fuera del directorio de modelos.")
        digest = sha256()
        try:
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
        except FileNotFoundError:
            results[relative] = "missing"
            continue
        results[relative] = "verified" if digest.hexdigest() == expected.lower() else "hash_mismatch"
    return results


def resolve_model_weights(name):
    try:
        spec = _WEIGHTS[name]
    except KeyError as exc:
        raise ValueError(f"Modelo de pesos desconocido: {name}") from exc

    custom_path = os.environ.get(spec["environment"])
    if custom_path:
        path = Path(custom_path).expanduser()
        try:
            path = path.resolve()
        except (OSError, RuntimeError, ValueError) as exc:
            raise ModelWeightsError(
                f"La ruta configurada para {spec['label']} no es válida. "
                f"Corrige {spec['environment']}."
            ) from exc
        if not path.is_dir():
            raise ModelWeightsError(
                f"La ruta configurada para {spec['label']} no es una carpeta existente: {path}. "
                f"Corrige {spec['environment']}."
            )
    else:
        path = find_model(spec["relative_path"])
        if path is None:
            path = heavy_resources_root() / "Models" / spec["relative_path"]
        try:
            path = Path(path).expanduser().resolve()
        except (OSError, RuntimeError, ValueError) as exc:
            raise ModelWeightsError(
                f"No se pudo resolver la ubicación local de {spec['label']}. "
                "Comprueba la carpeta de recursos configurada."
            ) from exc
        if path.exists() and not path.is_dir():
            raise ModelWeightsError(
                f"La ubicación local de {spec['label']} existe pero no es una carpeta: {path}."
            )

    return path, (path / spec["marker"]).is_file()


def missing_model_weights(*, skip_background_removal=False):
    required = ("triposg",) if skip_background_removal else ("triposg", "rmbg")
    missing = []
    for name in required:
        _, available = resolve_model_weights(name)
        if not available:
            missing.append(_WEIGHTS[name]["label"])
    return missing


def ensure_model_weights(*, allow_download=False, skip_background_removal=False, downloader=None):
    required = ("triposg",) if skip_background_removal else ("triposg", "rmbg")
    resolved = {}
    for name in required:
        spec = _WEIGHTS[name]
        path, available = resolve_model_weights(name)
        if available:
            resolved[name] = path
            continue
        if not allow_download:
            raise ModelWeightsError(
                f"No se encontraron los pesos de {spec['label']} en {path}. "
                "No se inició ninguna descarga. Autorízala en Studio o vuelve a ejecutar "
                "con --allow-model-download."
            )
        if downloader is None:
            raise ValueError("Se requiere una función de descarga para obtener pesos.")
        try:
            downloader(repo_id=spec["repository"], local_dir=str(path))
        except (OSError, ValueError) as exc:
            raise ModelWeightsError(
                f"No se pudo descargar {spec['label']}. Comprueba la conexión, el acceso al "
                f"repositorio y los permisos de escritura en {path}; puedes volver a intentarlo. "
                f"Detalle: {exc}"
            ) from exc
        if not (path / spec["marker"]).is_file():
            raise ModelWeightsError(
                f"La descarga de {spec['label']} terminó sin crear {spec['marker']} en {path}. "
                "Comprueba los archivos y vuelve a intentarlo."
            )
        resolved[name] = path
    return resolved
