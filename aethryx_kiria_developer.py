"""Local source navigation and explicitly invoked developer operations."""

import argparse
import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from aethryx_runtime import find_git_executable
from aethryx_workers import run_worker_checked, terminate_worker


TEST_TARGETS = {
    "developer": "test_kiria_developer.py",
    "patch": "test_kiria_patch.py",
    "sentinel_fixes": "test_sentinel_audit_fixes.py",
    "charactergen": "test_charactergen.py",
    "oneclick": "test_aethryx_oneclick.py",
}
_COMMAND = re.compile(r"^(código|codigo|docs|leer docs|diagnóstico|diagnostico)\s+(.{1,160})$", re.IGNORECASE)
_HEADING = re.compile(r"^#{1,6}\s+(\S.*)$")
_TRACEBACK_FRAME = re.compile(r'^\s*File ["\']([^"\']+)["\'], line ([1-9][0-9]*)')
_ABSOLUTE_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]|/(?:home|users|mnt|tmp)/)[^\s'\"<>]+")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_MAX_BYTES = 384 * 1024
_MAX_CONTEXT_CHARS = 2400
_STOP_WORDS = {
    "a", "al", "algo", "como", "con", "cual", "cuales", "de", "del", "donde", "el", "en", "es",
    "esta", "este", "explica", "funcion", "la", "las", "lo", "los", "me", "mi", "muestra", "para",
    "por", "que", "se", "si", "sobre", "su", "un", "una", "y", "the", "what", "where", "which",
    "how", "does", "is", "are", "this", "that", "from", "with", "and",
}
_SENSITIVE_PATH_PARTS = {".aws", ".azure", ".ssh", "credentials", "secrets", "private"}
_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"(?i)\b(?:sk|hf)_[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
               re.DOTALL),
    re.compile(r"""(?i)(\b[\w-]*(?:api[_-]?key|access[_-]?token|password|secret|credential)[\w-]*\s*[:=]\s*['"])[^'"]{8,}(['"])"""),
)
_PROJECT_INDEX_CACHE = {}
DIAGNOSTICS = {
    "memoria": {
        "file": "aethryx_charactergen.py", "symbol": "_admit",
        "check": "Compara los recursos disponibles con los mínimos de la etapa.",
        "proposal": "Añadir una regresión de presión reproducible antes de modificar la admisión.",
        "test_target": "charactergen",
    },
    "unity": {
        "file": "aethryx_unity.py", "symbol": "import_in_isolated_unity",
        "check": "Distingue el código 199 del cliente de licencias de un fallo del importador.",
        "proposal": "Contrastar el arranque vacío con la importación en proyectos aislados.",
    },
    "json": {
        "file": "studio_project.py", "symbol": "validate_finite_json",
        "check": "Identifica el campo geométrico, de transformación o métrica indicado en el traceback.",
        "proposal": "Añadir una regresión con el campo exacto y conservar el manifiesto previo al fallo.",
        "test_target": "oneclick",
    },
}


def redact_sensitive(text):
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return _ABSOLUTE_PATH.sub("[LOCAL_PATH]", text)


def _tracked_sources(root):
    git = find_git_executable() or "git"
    paths = run_worker_checked(
        [git, "ls-files", "--cached", "-z", "--", "*.py", "*.md"], cwd=root,
        timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    for raw in sorted(set(paths.decode("utf-8").split("\0"))):
        if not raw:
            continue
        relative = Path(raw)
        if relative.is_absolute() or ".." in relative.parts or any(part.startswith(".") for part in relative.parts):
            continue
        if any(part.casefold() in _SENSITIVE_PATH_PARTS
               or part.casefold().startswith((".env", "secret", "credential"))
               for part in relative.parts):
            continue
        if relative.parts[0].casefold() in {"external", "user_images", "pretrained_weights", "models"}:
            continue
        candidate = root / relative
        if candidate.resolve() != candidate or not candidate.is_file() or candidate.stat().st_size > _MAX_BYTES:
            continue
        yield relative.as_posix(), candidate


def _symbols(nodes, prefix=""):
    for node in nodes:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            name = prefix + node.name
            yield name, node.lineno, "class" if isinstance(node, ast.ClassDef) else "function"
            if isinstance(node, ast.ClassDef):
                yield from _symbols(node.body, name + ".")


def _definition_nodes(node):
    if isinstance(node, ast.ClassDef):
        yield node.name, node, "class"
        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield f"{node.name}.{child.name}", child, "function"
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        yield node.name, node, "function"


def _headings(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            delimiter = marker.group(1)
            if fence is None:
                fence = delimiter
            elif delimiter[0] == fence[0] and len(delimiter) >= len(fence):
                fence = None
        elif fence is None and (match := _HEADING.match(line)):
            yield match.group(1)[:120], number


def _terms(text):
    return {word.casefold() for word in _WORD.findall(text) if len(word) > 1}


def _module_name(relative):
    path = Path(relative).with_suffix("")
    parts = list(path.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve_local_module(module, module_paths):
    if not module:
        return None
    candidate = module
    while candidate:
        if candidate in module_paths:
            return module_paths[candidate]
        candidate = candidate.rpartition(".")[0]
    return None


def _project_records(root):
    sources = list(_tracked_sources(root))
    signature = tuple((relative, path.stat().st_mtime_ns, path.stat().st_size) for relative, path in sources)
    cache_key = str(root)
    cached = _PROJECT_INDEX_CACHE.get(cache_key)
    if cached and cached[0] == signature:
        return cached[1]
    module_paths = {_module_name(relative): relative for relative, _ in sources if relative.endswith(".py")}
    records = []
    dependencies = {}
    for relative, path in sources:
        text = path.read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        if relative.endswith(".md"):
            for title, line in _headings(text):
                end = min(len(lines), line + 7)
                records.append({
                    "file": relative, "line": line, "end_line": end, "name": title,
                    "kind": "documentation", "excerpt": redact_sensitive("\n".join(lines[line - 1:end]))[:900],
                })
            continue
        try:
            tree = ast.parse(text, filename=relative)
        except (SyntaxError, UnicodeError):
            continue
        imports = []
        package = (_module_name(relative).rsplit(".", 1)[0]
                   if not relative.endswith("__init__.py") else _module_name(relative))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    local = _resolve_local_module(alias.name, module_paths)
                    if local:
                        imports.append((local, node.lineno, alias.name))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level:
                    try:
                        module = importlib.util.resolve_name("." * node.level + module, package)
                    except (ImportError, ValueError):
                        continue
                local = _resolve_local_module(module, module_paths)
                if local:
                    imports.append((local, node.lineno, module))
                for alias in node.names:
                    local = _resolve_local_module(f"{module}.{alias.name}", module_paths)
                    if local:
                        imports.append((local, node.lineno, f"{module}.{alias.name}"))
        dependencies[relative] = sorted(set(imports), key=lambda item: (item[1], item[0]))
        module_doc = ast.get_docstring(tree)
        records.append({
            "file": relative, "line": 1, "end_line": min(len(lines), 8),
            "name": Path(relative).stem, "kind": "module",
            "excerpt": redact_sensitive((module_doc or "").strip() or "\n".join(lines[:8]))[:900],
        })
        for node in tree.body:
            for name, definition, kind in _definition_nodes(node):
                start = definition.lineno
                end = min(getattr(definition, "end_lineno", start), start + 24)
                doc = ast.get_docstring(definition) or ""
                excerpt = "\n".join(lines[start - 1:end])
                records.append({
                    "file": relative, "line": start, "end_line": end,
                    "name": name, "kind": kind,
                    "excerpt": redact_sensitive((doc + "\n" + excerpt).strip())[:1200],
                })
    for record in records:
        if record["file"].endswith(".py"):
            record["dependencies"] = [
                {"file": local, "line": line, "module": module, "citation": f"{record['file']}:{line}"}
                for local, line, module in dependencies.get(record["file"], [])
            ][:8]
    _PROJECT_INDEX_CACHE.clear()
    _PROJECT_INDEX_CACHE[cache_key] = (signature, records)
    return records


def retrieve_project_context(question, root=None, *, limit=6):
    """Answer natural-language code and doc queries with AST symbols, dependencies, and bounded excerpts."""
    if not isinstance(question, str) or not question.strip() or len(question) > 300:
        return {"status": "unavailable", "reason": "La consulta debe tener entre 1 y 300 caracteres.",
                "matches": [], "untrusted_data": True}
    query_terms = _terms(question) - _STOP_WORDS
    if not query_terms:
        return {"status": "unavailable", "reason": "No hay términos de búsqueda suficientes.",
                "matches": [], "untrusted_data": True}
    root = Path(root or Path(__file__).parent).resolve()
    try:
        records = _project_records(root)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return {"status": "unavailable", "reason": "No se pudo leer el índice local del checkout.",
                "matches": [], "untrusted_data": True}
    ranked = []
    for record in records:
        name_terms = _terms(record["name"])
        path_terms = _terms(record["file"])
        excerpt_terms = _terms(record["excerpt"])
        score = sum(
            (7 if term in name_terms else 0)
            + (4 if term in path_terms else 0)
            + (2 if term in excerpt_terms else 0)
            for term in query_terms
        )
        if score:
            ranked.append((score, record))
    ranked.sort(key=lambda item: (-item[0], item[1]["file"], item[1]["line"]))
    matches = []
    used = 0
    for _score, record in ranked:
        remaining = _MAX_CONTEXT_CHARS - used
        if remaining <= 0:
            break
        excerpt = record["excerpt"][:min(remaining, 1200)]
        if not excerpt:
            continue
        match = {
            "file": record["file"], "line": record["line"], "end_line": record["end_line"],
            "symbol": record["name"], "kind": record["kind"],
            "citation": f"{record['file']}:{record['line']}",
            "excerpt": excerpt, "untrusted_data": True,
        }
        if record.get("dependencies"):
            match["dependencies"] = record["dependencies"]
        matches.append(match)
        used += len(excerpt)
        if len(matches) >= max(1, min(limit, 8)):
            break
    return {
        "status": "available" if matches else "unavailable",
        "matches": matches,
        "context_chars": used,
        "untrusted_data": True,
    }


def diagnose_traceback(traceback_text, root=None, *, limit=12):
    """Inspect a new Python traceback against tracked checkout files and propose next diagnostic steps."""
    if not isinstance(traceback_text, str) or not traceback_text.strip() or len(traceback_text) > 12000:
        return {"status": "unavailable", "reason": "El traceback debe tener entre 1 y 12.000 caracteres.",
                "frames": [], "untrusted_data": True}
    root = Path(root or Path(__file__).parent).resolve()
    try:
        sources = {relative: path for relative, path in _tracked_sources(root)}
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return {"status": "unavailable", "reason": "No se pudo leer el índice local del checkout.",
                "frames": [], "untrusted_data": True}
    frames = []
    for line in traceback_text.splitlines():
        match = _TRACEBACK_FRAME.match(line)
        if not match:
            continue
        filename, raw_line = match.groups()
        candidate = Path(filename)
        if candidate.is_absolute():
            try:
                relative = candidate.resolve().relative_to(root).as_posix()
            except (OSError, ValueError):
                continue
        else:
            relative = candidate.as_posix()
        path = sources.get(relative)
        if path is None or not relative.endswith(".py"):
            continue
        number = int(raw_line)
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            continue
        start = max(1, number - 2)
        end = min(len(lines), number + 2)
        context_block = "\n".join(f"{idx}: {lines[idx - 1]}" for idx in range(start, end + 1))
        frames.append({
            "file": relative, "line": number, "citation": f"{relative}:{number}",
            "excerpt": redact_sensitive(lines[number - 1] if number <= len(lines) else "")[:300],
            "context": redact_sensitive(context_block)[:600],
            "untrusted_data": True,
        })
        if len(frames) >= max(1, min(limit, 20)):
            break
    summary = next((line.strip()[-300:] for line in reversed(traceback_text.splitlines()) if line.strip()), "")
    summary = redact_sensitive(summary)
    suspected_test = None
    if frames:
        stem = Path(frames[-1]["file"]).stem
        candidate_test = root / "tests" / f"test_{stem}.py"
        if candidate_test.is_file():
            suspected_test = f"tests/test_{stem}.py"
    return {
        "status": "available" if frames else "unavailable",
        "summary": summary,
        "frames": frames,
        "suspected_test_file": suspected_test,
        "proposal": (
            f"Revisar {frames[-1]['citation']} y añadir una regresión en {suspected_test or 'tests/'}."
            if frames else "Proporciona un traceback con marcos dentro del repositorio."
        ),
        "untrusted_data": True,
    }


def explicit_developer_query(question):
    return isinstance(question, str) and bool(_COMMAND.fullmatch(question.strip()))


def conversation_code_evidence(question, root=None):
    """Supply bounded, untrusted excerpts only on the explicit code conversation route."""
    prefix = "contexto código:"
    if not question.casefold().startswith(prefix):
        return None
    query = question[len(prefix):].strip()
    result = retrieve_project_context(query, root, limit=2)
    return {"status": result["status"], "source": "deterministic_code_index", "untrusted_data": True,
            "matches": [{"citation": hit["citation"], "excerpt": hit["excerpt"][:320]}
                        for hit in result.get("matches", [])]}


def answer_developer_question(question, root=None):
    """Return bounded navigation data for prefix commands or natural-language code/diagnostic queries."""
    if not isinstance(question, str) or len(question) > 300:
        return None
    stripped = question.strip()
    if not stripped:
        return None
    match = _COMMAND.fullmatch(stripped)
    if match is None:
        if "traceback" in stripped.casefold() or 'file "' in stripped.casefold():
            tb = diagnose_traceback(stripped, root)
            if tb["status"] == "available":
                return tb
        ctx = retrieve_project_context(stripped, root)
        return ctx if ctx["matches"] else None
    command, query = match.group(1).casefold(), match.group(2).strip()
    if command in {"diagnóstico", "diagnostico"}:
        known = DIAGNOSTICS.get(query.casefold())
        return ({"status": "available", "proposal_only": True, **known} if known else
                {"status": "unavailable", "reason": "Temas de diagnóstico: memoria, Unity y JSON."})
    root = Path(root or Path(__file__).parent).resolve()
    hits = []
    try:
        for relative, path in _tracked_sources(root):
            if command == "leer docs":
                request = re.fullmatch(r"([\w./-]+\.md)(?:\s+([1-9][0-9]{0,4}))?", query)
                if not request or relative.casefold() != request.group(1).casefold():
                    continue
                line = int(request.group(2) or "1")
                excerpt = path.read_text(encoding="utf-8-sig").splitlines()[line - 1:line + 11]
                hits.append({"file": relative, "line": line,
                             "excerpt": "\n".join(excerpt)[:1600], "source": "local_document"})
                break
            if command == "docs" and relative.endswith(".md"):
                for title, line in _headings(path.read_text(encoding="utf-8-sig")):
                    if all(term in (relative + " " + title).casefold() for term in query.casefold().split()):
                        hits.append((0, {"file": relative, "line": line, "heading": title}))
            elif command in {"código", "codigo"} and relative.endswith(".py"):
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=relative)
                except (SyntaxError, UnicodeError):
                    continue
                for name, line, kind in _symbols(tree.body):
                    folded = name.casefold()
                    if query.casefold() in folded:
                        rank = 0 if folded.rsplit(".", 1)[-1] == query.casefold() else 1
                        hits.append((rank, {"file": relative, "line": line, "symbol": name, "kind": kind}))
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return {"status": "unavailable", "reason": "El índice de fuentes requiere un checkout local de Git."}
    if command != "leer docs":
        hits = [item for _, item in sorted(hits, key=lambda pair: (pair[0], pair[1]["file"], pair[1]["line"]))[:12]]
    return {"status": "available" if hits else "unavailable", "matches": hits}


def run_developer_tests(target, root=None, *, cancel=None):
    """Run a fixed test target with project imports, isolated Studio data, and cooperative cancellation."""
    pattern = TEST_TARGETS.get(target)
    if pattern is None:
        raise ValueError("Suite de pruebas fuera de la lista permitida.")
    root = Path(root or Path(__file__).parent).resolve()
    test_files = tuple((root / "tests").glob(pattern))
    if getattr(sys, "frozen", False) or not any(path.is_file() for path in test_files):
        raise ValueError("Ejecuta las pruebas desde el checkout de desarrollo con su Python local.")
    if cancel is not None and cancel.is_set():
        raise InterruptedError("La suite local se canceló antes de iniciarse.")
    inherited = {"SYSTEMROOT", "WINDIR", "PATH", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP"}
    env = {key: value for key, value in os.environ.items() if key.upper() in inherited}
    launcher = "import sys,unittest;sys.path.insert(0,sys.argv[1]);unittest.main(module=None,argv=sys.argv[2:])"
    with TemporaryDirectory(prefix="aethryx-kiria-tests-") as folder:
        env.update(AETHRYX_DATA_DIR=folder, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUTF8="1")
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", launcher, str(root), "unittest",
             "discover", "-s", str(root / "tests"), "-p", pattern],
            cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        deadline = monotonic() + 120
        try:
            while True:
                if cancel is not None and cancel.is_set():
                    terminate_worker(process)
                    process.communicate()
                    raise InterruptedError("La suite local se canceló.")
                remaining = deadline - monotonic()
                if remaining <= 0:
                    terminate_worker(process)
                    process.communicate()
                    raise TimeoutError("La suite local superó los 120 segundos.")
                try:
                    stdout, stderr = process.communicate(timeout=min(0.25, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                terminate_worker(process)
                process.communicate()
    return {"target": target, "exit_code": process.returncode,
            "summary": (stderr or stdout)[-2000:]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query")
    group.add_argument("--test", choices=TEST_TARGETS)
    args = parser.parse_args()
    result = answer_developer_question(args.query) if args.query else run_developer_tests(args.test)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    raise SystemExit(result.get("exit_code", 0) if isinstance(result, dict) else 0)
