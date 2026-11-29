"""Private, local feedback queue with allowlisted export."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

from studio_metadata import VERSION_LABEL


FINDINGS = {
    "cuda_memory": "El mensaje informa memoria insuficiente en el allocator CUDA.",
    "ram_admission": "El worker informa RAM libre insuficiente para el perfil.",
    "missing_dependency": "El worker informa una dependencia Python ausente.",
    "unclassified": "El mensaje disponible no permite identificar la causa.",
}
CATEGORIES = {"error", "compatibilidad", "rendimiento", "sugerencia"}
STAGES = {"generacion", "general"}


def classify_worker_error(message):
    text = message.casefold()
    if "cuda out of memory" in text or "cudamemoryerror" in text:
        return "cuda_memory"
    if "aplazado por memoria ram" in text:
        return "ram_admission"
    if "modulenotfounderror" in text:
        return "missing_dependency"
    return "unclassified"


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

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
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
            return [dict(row) for row in db.execute("SELECT * FROM feedback ORDER BY last_seen DESC")]

    def forget(self, identifier):
        with closing(self._connect()) as db, db:
            return db.execute("DELETE FROM feedback WHERE id = ?", (identifier,)).rowcount == 1

    def export_summary(self, identifier):
        row = next((record for record in self.entries() if record["id"] == identifier), None)
        if row is None:
            raise ValueError("El informe local ya no está disponible.")
        return {key: row[key] for key in ("id", "version", "category", "stage", "finding", "occurrences", "state")}
