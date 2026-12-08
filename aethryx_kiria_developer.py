"""Local source navigation and explicitly invoked developer operations."""

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from aethryx_workers import run_worker_checked


TEST_TARGETS = {
    "developer": "test_kiria_developer.py",
    "charactergen": "test_charactergen.py",
    "oneclick": "test_aethryx_oneclick.py",
}
_COMMAND = re.compile(r"^(código|codigo|docs|leer docs|diagnóstico|diagnostico)\s+(.{1,160})$", re.IGNORECASE)
_HEADING = re.compile(r"^#{1,6}\s+(\S.*)$")
_MAX_BYTES = 384 * 1024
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


def _tracked_sources(root):
    paths = run_worker_checked(
        ["git", "ls-files", "--cached", "-z", "--", "*.py", "*.md"], cwd=root,
        timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    for raw in sorted(set(paths.decode("utf-8").split("\0"))):
        if not raw:
            continue
        relative = Path(raw)
        if relative.is_absolute() or ".." in relative.parts or any(part.startswith(".") for part in relative.parts):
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


def answer_developer_question(question, root=None):
    """Return bounded navigation data for display in KIRIA's deterministic chat."""
    if not isinstance(question, str) or len(question) > 180 or not (match := _COMMAND.fullmatch(question.strip())):
        return None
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


def run_developer_tests(target, root=None):
    """Run a fixed test target with project imports and isolated Studio data."""
    pattern = TEST_TARGETS.get(target)
    if pattern is None:
        raise ValueError("Suite de pruebas fuera de la lista permitida.")
    root = Path(root or Path(__file__).parent).resolve()
    if getattr(sys, "frozen", False) or not (root / "tests" / pattern).is_file():
        raise ValueError("Ejecuta las pruebas desde el checkout de desarrollo con su Python local.")
    inherited = {"SYSTEMROOT", "WINDIR", "PATH", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP"}
    env = {key: value for key, value in os.environ.items() if key.upper() in inherited}
    launcher = "import sys,unittest;sys.path.insert(0,sys.argv[1]);unittest.main(module=None,argv=sys.argv[2:])"
    with TemporaryDirectory(prefix="aethryx-kiria-tests-") as folder:
        env.update(AETHRYX_DATA_DIR=folder, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUTF8="1")
        process = subprocess.run(
            [sys.executable, "-I", "-B", "-c", launcher, str(root), "unittest",
             "discover", "-s", str(root / "tests"), "-p", pattern],
            cwd=folder, env=env, capture_output=True, encoding="utf-8", errors="replace",
            timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return {"target": target, "exit_code": process.returncode,
            "summary": (process.stderr or process.stdout)[-2000:]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query")
    group.add_argument("--test", choices=TEST_TARGETS)
    args = parser.parse_args()
    result = answer_developer_question(args.query) if args.query else run_developer_tests(args.test)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    raise SystemExit(result.get("exit_code", 0) if isinstance(result, dict) else 0)
