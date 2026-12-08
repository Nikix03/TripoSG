"""Private, local feedback queue with allowlisted export."""

from contextlib import closing
from hashlib import sha256
import json
import re
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

from studio_metadata import VERSION_LABEL


FINDINGS = {
    "cuda_memory": "El mensaje informa memoria insuficiente en el allocator CUDA.",
    "ram_admission": "El worker informa RAM libre insuficiente para el perfil.",
    "missing_dependency": "El worker informa una dependencia Python ausente.",
    "driver_incompatible": "El mensaje CUDA indica un controlador incompatible o insuficiente.",
    "missing_model": "El worker informa que falta un archivo de modelo.",
    "missing_npu": "El mensaje indica que el runtime no dispone de un dispositivo NPU.",
    "nonfinite_data": "La etapa encontró un número no finito en los datos del avatar.",
    "unclassified": "El mensaje disponible no permite identificar la causa.",
}
CATEGORIES = {"error", "compatibilidad", "rendimiento", "sugerencia"}
STAGES = {"generacion", "general"}
RESOLUTION_STATES = ("recibido", "en revisión", "reproducido", "en desarrollo",
                     "corregido", "publicado", "cerrado")
REPORT_PRIORITIES = ("baja", "normal", "alta")


ACTIONS = {
    "cuda_memory": "Revisa el presupuesto del allocator y prueba un motor o una resolución con menor demanda.",
    "ram_admission": "Comprueba la RAM libre antes de reintentar con el mismo perfil.",
    "missing_dependency": "Comprueba la dependencia con el diagnóstico del entorno.",
    "driver_incompatible": "Comprueba el controlador con el inventario y los requisitos oficiales.",
    "missing_model": "Comprueba que el modelo autorizado exista en su ubicación configurada.",
    "missing_npu": "Comprueba el dispositivo y el runtime con la sonda aislada. Puedes seguir con CPU.",
    "nonfinite_data": "Consulta el campo indicado en la traza. Conserva el ajuste anterior y revisa la entrada antes de reintentar.",
}


def diagnostic_summary(code):
    code = code if code in FINDINGS else "unclassified"
    return {"source": "deterministic-local", "code": code, "finding": FINDINGS[code],
            "action": ACTIONS.get(code, "Consulta la etapa y el diagnóstico local antes de reintentar."),
            "confirmed_root_cause": False}


def classify_worker_error(message):
    text = message.casefold()
    if any(fragment in text for fragment in (
        "cuda out of memory", "cudamemoryerror", "cuda error: out of memory",
        "cuda_error_out_of_memory",
    )):
        return "cuda_memory"
    if "aplazado por memoria ram" in text or "ram insuficiente" in text:
        return "ram_admission"
    if "número no finito" in text or "out of range float values are not json compliant" in text:
        return "nonfinite_data"
    if "cuda driver version is insufficient" in text or "cuda driver too old" in text:
        return "driver_incompatible"
    if "no se encontr" in text and ("modelo local" in text or "checkpoint" in text):
        return "missing_model"
    if "npu" in text and ("device is not available" in text or "no devices found" in text):
        return "missing_npu"
    if "modulenotfounderror" in text:
        return "missing_dependency"
    return "unclassified"


_PRIVATE_LINE = re.compile(
    r"(?i)(?:[a-z]:[\\/]|\\\\|https?://|(?:^|\s)(?:[/~][\w.]|file:)|"
    r"\b(?:token|api[_ -]?key|bearer|password|passwd|secret|credential|authorization|clave|contraseña)\b|"
    r"\b(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9_-]+|[\w.+-]+@[\w.-]+\.[a-z]{2,})"
)


def sanitize_description(description):
    return "\n".join("[contenido omitido]" if _PRIVATE_LINE.search(line) else line
                      for line in description.splitlines())[:2000]


class LocalFeedback:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS feedback (
                id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL UNIQUE, version TEXT NOT NULL,
                category TEXT NOT NULL, stage TEXT NOT NULL, finding TEXT NOT NULL,
                description TEXT NOT NULL, occurrences INTEGER NOT NULL,
                state TEXT NOT NULL, last_seen REAL NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS feedback_history (
                sequence INTEGER PRIMARY KEY,
                report_id TEXT NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
                previous_state TEXT NOT NULL, state TEXT NOT NULL,
                priority TEXT NOT NULL, comment TEXT NOT NULL, changed_at REAL NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS feedback_history_report ON feedback_history(report_id, sequence)")

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def record(self, category, stage, finding, description="", *, consent=False):
        if not consent:
            raise PermissionError("Confirma el registro local del informe.")
        if category not in CATEGORIES or stage not in STAGES or finding not in FINDINGS:
            raise ValueError("Datos de diagnóstico fuera de catálogo.")
        description = description.strip()[:2000]
        normalized = " ".join(description.casefold().split()) if finding == "unclassified" else ""
        fingerprint = sha256(json.dumps([VERSION_LABEL, category, stage, finding, normalized]).encode()).hexdigest()
        with closing(self._connect()) as db, db:
            db.execute("""INSERT INTO feedback VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'recibido', ?)
                        ON CONFLICT(fingerprint) DO UPDATE SET
                        occurrences = occurrences + 1, last_seen = excluded.last_seen""",
                       (uuid4().hex, fingerprint, VERSION_LABEL, category, stage, finding, description, time()))
            return db.execute("SELECT id FROM feedback WHERE fingerprint = ?", (fingerprint,)).fetchone()["id"]

    def entries(self):
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM feedback WHERE last_seen < ?", (time() - 30 * 86400,))
            return [dict(row) for row in db.execute("""SELECT feedback.*,
                COALESCE((SELECT priority FROM feedback_history WHERE report_id = feedback.id
                          ORDER BY sequence DESC LIMIT 1), 'normal') AS priority
                FROM feedback ORDER BY last_seen DESC""")]

    def update_resolution(self, identifier, state, priority, comment=""):
        if state not in RESOLUTION_STATES or priority not in REPORT_PRIORITIES or not isinstance(comment, str):
            raise ValueError("Revisa el estado, la prioridad y el comentario del informe.")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT state FROM feedback WHERE id = ?", (identifier,)).fetchone()
            if previous is None:
                raise ValueError("El informe local ya no está disponible.")
            db.execute("UPDATE feedback SET state = ? WHERE id = ?", (state, identifier))
            db.execute("""INSERT INTO feedback_history
                (report_id, previous_state, state, priority, comment, changed_at) VALUES (?, ?, ?, ?, ?, ?)""",
                       (identifier, previous["state"], state, priority, sanitize_description(comment), time()))

    def resolution_history(self, identifier):
        with closing(self._connect()) as db:
            return [dict(row) for row in db.execute("""SELECT previous_state, state, priority, comment, changed_at
                FROM feedback_history WHERE report_id = ? ORDER BY sequence""", (identifier,))]

    def forget(self, identifier):
        with closing(self._connect()) as db, db:
            return db.execute("DELETE FROM feedback WHERE id = ?", (identifier,)).rowcount == 1

    def export_summary(self, identifier, *, include_description=False):
        row = next((record for record in self.entries() if record["id"] == identifier), None)
        if row is None:
            raise ValueError("El informe local ya no está disponible.")
        summary = {key: row[key] for key in ("id", "version", "category", "stage", "finding", "occurrences", "state")}
        if include_description:
            summary["description"] = sanitize_description(row["description"])
        return summary
