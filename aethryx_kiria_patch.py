"""Approval-gated, project-local patch application and recovery."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
from datetime import datetime, timezone
import uuid


_DIFF_HEADER = re.compile(r"^diff --git a/([A-Za-z0-9._/-]+) b/([A-Za-z0-9._/-]+)$", re.MULTILINE)
_PATCH_ID = re.compile(r"^[0-9a-f]{32}$")
_MAX_PATCH_BYTES = 32 * 1024
_MAX_FILES = 4
_MAX_FILE_BYTES = 2 * 1024 * 1024
_MAX_ACTION_LOG_BYTES = 2 * 1024 * 1024
_RESTRICTED_PATHS = {"external", "models", "pretrained_weights", "secrets", "credentials", "user_images"}
_PROTECTED_BRANCHES = {"main", "master", "development", "codex/development",
                       "copilot/development", "kiria/genesis-rebirth"}
_ACTIONS = {
    "task_started", "read_authorized", "read_denied", "context_ready", "proposal_ready",
    "write_authorized", "write_denied", "test_authorized", "test_denied",
    "git_authorized", "git_denied", "patch_apply_started", "patch_applied", "test_started",
    "tests_finished", "rollback_authorized", "patch_rolled_back", "traceback_started",
    "traceback_analyzed", "task_cancelled", "task_failed",
}
_OUTCOMES = {"started", "completed", "denied", "failed", "cancelled", "passed", "failed_tests", "applied",
             "rolled_back", "unavailable"}


def _git(root, args, *, input_text=None, timeout=10):
    from aethryx_runtime import find_git_executable

    executable = find_git_executable()
    if executable is None or Path(executable).resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("No se encontró una instalación Git externa al worktree.")
    allowed = {
        "SYSTEMROOT", "WINDIR", "PATH", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP",
        "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA",
    }
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    process = subprocess.run(
        [str(Path(executable).resolve()), "-c", "core.autocrlf=true", "-c", "core.fsmonitor=false", *args],
        cwd=root, input=input_text, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), shell=False,
    )
    if process.returncode:
        raise ValueError("La operación Git local no pudo validar el parche.")
    return process.stdout.strip()


def _worktree(root):
    root = Path(root).resolve()
    top = Path(_git(root, ["rev-parse", "--show-toplevel"])).resolve()
    if top != root:
        raise ValueError("La ruta autorizada debe ser la raíz exacta del worktree.")
    branch = _git(root, ["branch", "--show-current"])
    if not branch or branch.casefold() in _PROTECTED_BRANCHES:
        raise ValueError("Los cambios requieren una rama de trabajo independiente.")
    return root, branch


def _patch_files(patch, root):
    if not isinstance(patch, str) or not patch.strip() or len(patch.encode("utf-8")) > _MAX_PATCH_BYTES:
        raise ValueError("El parche está vacío o supera 32 KiB.")
    headers = _DIFF_HEADER.findall(patch)
    if not headers or len(headers) > _MAX_FILES:
        raise ValueError("El parche debe modificar entre 1 y 4 archivos existentes.")
    paths = []
    for old, new in headers:
        if old != new or old.startswith("/") or any(not part or part.startswith(".") for part in old.split("/")):
            raise ValueError("Solo se permiten modificaciones de archivos dentro del proyecto.")
        if Path(old).suffix.casefold() not in {".py", ".md"}:
            raise ValueError("Solo se permiten cambios de código Python y documentación Markdown.")
        if any(part.casefold() in _RESTRICTED_PATHS
               or part.casefold().startswith(("secret", "credential", ".env"))
               for part in Path(old).parts):
            raise ValueError("El destino pertenece a una ruta local o sensible excluida.")
        if old in paths:
            raise ValueError("El parche repite una ruta.")
        candidate = root / Path(old)
        if (not candidate.is_file() or candidate.resolve() != candidate
                or candidate.stat().st_size > _MAX_FILE_BYTES):
            raise ValueError("El destino no es un archivo regular dentro del proyecto.")
        try:
            candidate.resolve().relative_to(root)
        except ValueError as exc:
            raise ValueError("El destino queda fuera del proyecto autorizado.") from exc
        paths.append(old)
    if re.search(
            r"(?m)^(?:new file mode|old mode|new mode|deleted file mode|rename from|rename to|"
            r"Binary files |GIT binary patch|literal [0-9]+|delta [0-9]+)", patch):
        raise ValueError("No se permiten cambiar modos, crear, borrar, renombrar ni parchear binarios.")
    for old, new in _DIFF_HEADER.findall(patch):
        if not re.search(rf"(?m)^--- a/{re.escape(old)}$", patch) or not re.search(
                rf"(?m)^\+\+\+ b/{re.escape(new)}$", patch):
            raise ValueError("Las cabeceras del parche no coinciden.")
    return paths


def inspect_patch(patch, root):
    """Return a review preview; this function never writes files or runs tests."""
    root = Path(root).resolve()
    paths = _patch_files(patch, root)
    return {"files": paths, "patch": patch, "sha256": hashlib.sha256(patch.encode("utf-8")).hexdigest(),
            "write_required": True, "git_apply_required": True}


def _validate_for_apply(patch, root):
    root, branch = _worktree(root)
    preview = inspect_patch(patch, root)
    operations = _git(root, ["apply", "--numstat", "-z", "-"], input_text=patch).split("\0")
    parsed_paths = []
    for operation in operations:
        if not operation:
            continue
        fields = operation.split("\t", 2)
        if len(fields) != 3 or not all(value.isdecimal() for value in fields[:2]):
            raise ValueError("Git detectó una operación fuera del formato revisado.")
        parsed_paths.append(fields[2])
    if sorted(parsed_paths) != sorted(preview["files"]):
        raise ValueError("Las rutas interpretadas por Git no coinciden con la revisión.")
    for relative in preview["files"]:
        _git(root, ["ls-files", "--error-unmatch", "--", relative])
        if _git(root, ["status", "--porcelain", "--untracked-files=no", "--", relative]):
            raise ValueError("No se modifica un archivo que ya tenga cambios del usuario.")
    _git(root, ["apply", "--check", "--whitespace=error", "-"], input_text=patch)
    return root, branch, preview


def _git_directory(root):
    value = Path(_git(root, ["rev-parse", "--git-dir"]))
    return value.resolve() if value.is_absolute() else (root / value).resolve()


def _metadata_path(root, directory, *parts):
    git_dir = _git_directory(root)
    base = git_dir / directory
    for candidate in (base, *(base / Path(*parts[:index]) for index in range(1, len(parts) + 1))):
        if candidate.is_symlink():
            raise ValueError("La ruta de metadatos de KIRIA no puede ser un enlace simbólico.")
        try:
            candidate.resolve().relative_to(git_dir)
        except ValueError as exc:
            raise ValueError("Los metadatos deben permanecer dentro del Git dir del worktree.") from exc
    return base.joinpath(*parts)


def record_action(log_path, action, *, task_hash=None, files=(), test_target=None, outcome="completed",
                  backup_id=None, exit_code=None, artifact_hash=None):
    """Append bounded, content-free task events to local KIRIA data."""
    if action not in _ACTIONS or outcome not in _OUTCOMES:
        raise ValueError("Evento de auditoría fuera de la lista permitida.")
    if task_hash is not None and (not isinstance(task_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", task_hash)):
        raise ValueError("La huella de tarea debe ser SHA-256.")
    if not isinstance(files, (list, tuple)) or len(files) > _MAX_FILES:
        raise ValueError("La auditoría admite hasta cuatro rutas relativas.")
    safe_files = []
    for path in files:
        if (not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9._/-]{1,240}", path)
                or path.startswith((".", "/")) or any(part in {"", ".", ".."} for part in path.split("/"))):
            raise ValueError("La auditoría no admite rutas externas.")
        safe_files.append(path)
    from aethryx_kiria_developer import TEST_TARGETS
    if test_target is not None and test_target not in TEST_TARGETS:
        raise ValueError("La auditoría solo admite suites permitidas.")
    if backup_id is not None and (not isinstance(backup_id, str) or not _PATCH_ID.fullmatch(backup_id)):
        raise ValueError("Identificador de recuperación inválido.")
    if artifact_hash is not None and (
            not isinstance(artifact_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", artifact_hash)):
        raise ValueError("La huella del artefacto debe ser SHA-256.")
    if exit_code is not None and (not isinstance(exit_code, int) or not -2 <= exit_code <= 255):
        raise ValueError("Código de suite no válido para el registro.")
    log_path = Path(log_path)
    if log_path.name != "autonomous-actions.jsonl":
        raise ValueError("La ruta del registro local no está permitida.")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if log_path.is_symlink():
        raise ValueError("El registro de acciones no puede ser un enlace simbólico.")
    entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action": action, "outcome": outcome, "task_sha256": task_hash,
        "files": safe_files, "test_target": test_target, "backup_id": backup_id, "exit_code": exit_code,
        "artifact_sha256": artifact_hash,
    }
    encoded = json.dumps(entry, ensure_ascii=True) + "\n"
    current_size = log_path.stat().st_size if log_path.exists() else 0
    reserve = 8192 if action in {"patch_apply_started", "patch_applied", "test_started"} else 0
    if current_size + len(encoded.encode("utf-8")) + reserve > _MAX_ACTION_LOG_BYTES:
        raise ValueError("El registro local alcanzó su límite de 2 MiB.")
    with log_path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)
    return {"recorded": True, "action": action, "timestamp_utc": entry["timestamp_utc"]}


def _write_manifest(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(data, stream, ensure_ascii=False, indent=2)
    os.replace(temporary, path)


def apply_reviewed_patch(patch, root, *, write_approved=False, git_approved=False):
    """Apply a reviewed patch only after distinct write and Git approvals."""
    if not write_approved:
        raise PermissionError("Falta la aprobación explícita de escritura.")
    if not git_approved:
        raise PermissionError("Falta el permiso explícito para ejecutar git apply.")
    root, branch, preview = _validate_for_apply(patch, root)
    backup_id = uuid.uuid4().hex
    backup_dir = _metadata_path(root, "kiria-patch-backups", backup_id)
    files_dir = backup_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=False)
    entries = []
    for relative in preview["files"]:
        source = root / relative
        original = source.read_bytes()
        if source.read_bytes() != original:
            raise ValueError("El archivo cambió mientras se preparaba la copia.")
        backup = files_dir / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(original)
        entries.append({
            "path": relative, "original_sha256": hashlib.sha256(original).hexdigest(),
            "applied_sha256": None, "mode": stat.S_IMODE(source.stat().st_mode),
        })
    manifest_path = backup_dir / "manifest.json"
    if manifest_path.exists() and (manifest_path.is_symlink() or
                                   manifest_path.resolve().parent != backup_dir.resolve()):
        raise ValueError("La copia de recuperación tiene una ruta inválida.")
    manifest = {"version": 1, "id": backup_id, "branch": branch, "state": "prepared",
                "files": entries, "patch_sha256": preview["sha256"]}
    _write_manifest(manifest_path, manifest)
    for entry in entries:
        if (_git(root, ["status", "--porcelain", "--untracked-files=no", "--", entry["path"]])
                or hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest() != entry["original_sha256"]):
            raise ValueError("El destino cambió antes de aplicar el parche.")
    _git(root, ["apply", "--whitespace=error", "-"], input_text=patch)
    for entry in entries:
        entry["applied_sha256"] = hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest()
    manifest["state"] = "applied"
    _write_manifest(manifest_path, manifest)
    return {"backup_id": backup_id, "files": preview["files"], "state": manifest["state"]}


def rollback_reviewed_patch(backup_id, root, *, rollback_approved=False):
    """Restore only files still byte-identical to this proposal's applied output."""
    if not rollback_approved:
        raise PermissionError("Falta la aprobación explícita para revertir el parche.")
    if not isinstance(backup_id, str) or not _PATCH_ID.fullmatch(backup_id):
        raise ValueError("Identificador de recuperación inválido.")
    root, branch = _worktree(root)
    backup_dir = _metadata_path(root, "kiria-patch-backups", backup_id)
    manifest_path = _metadata_path(root, "kiria-patch-backups", backup_id, "manifest.json")
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("No existe un manifiesto de recuperación regular.")
    try:
        manifest_path.resolve().relative_to(backup_dir.resolve())
    except ValueError as exc:
        raise ValueError("El manifiesto de recuperación queda fuera del área privada.") from exc
    with manifest_path.open(encoding="utf-8") as stream:
        manifest = json.loads(stream.read(16385))
    if (not isinstance(manifest, dict) or manifest.get("version") != 1 or manifest.get("id") != backup_id
            or manifest.get("branch") != branch
            or manifest.get("state") != "applied" or not isinstance(manifest.get("files"), list)
            or not 1 <= len(manifest["files"]) <= _MAX_FILES):
        raise ValueError("La copia no corresponde a un parche aplicado recuperable.")
    restore = []
    seen = set()
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise ValueError("La copia de recuperación contiene una entrada inválida.")
        relative = entry.get("path")
        if not isinstance(relative, str) or relative not in _patch_files(
                f"diff --git a/{relative} b/{relative}\n--- a/{relative}\n+++ b/{relative}\n@@ -1 +1 @@\n-x\n+y\n",
                root):
            raise ValueError("La copia contiene una ruta no permitida.")
        target = root / relative
        if relative in seen:
            raise ValueError("La copia repite una ruta.")
        seen.add(relative)
        current = target.read_bytes()
        if hashlib.sha256(current).hexdigest() != entry.get("applied_sha256"):
            raise ValueError("El archivo cambió después del parche; no se sobrescribirá.")
        backup = _metadata_path(root, "kiria-patch-backups", backup_id, "files", *Path(relative).parts)
        if backup.is_symlink() or not backup.is_file():
            raise ValueError("La copia de recuperación no es un archivo regular.")
        try:
            backup.resolve().relative_to(backup_dir.resolve())
        except ValueError as exc:
            raise ValueError("La copia de recuperación queda fuera del área privada.") from exc
        original = backup.read_bytes()
        if hashlib.sha256(original).hexdigest() != entry.get("original_sha256"):
            raise ValueError("La copia de recuperación no coincide con su huella.")
        mode = entry.get("mode")
        if type(mode) is not int or not 0 <= mode <= 0o777:
            raise ValueError("El modo guardado es inválido.")
        restore.append((target, original, mode, entry["applied_sha256"]))
    for target, original, mode, applied_digest in restore:
        if target.resolve() != target or hashlib.sha256(target.read_bytes()).hexdigest() != applied_digest:
            raise ValueError("El archivo cambió antes de restaurar.")
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(original)
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    manifest["state"] = "rolled_back"
    _write_manifest(manifest_path, manifest)
    return {"backup_id": backup_id, "files": [str(path.relative_to(root)) for path, _, _, _ in restore],
            "state": manifest["state"]}
