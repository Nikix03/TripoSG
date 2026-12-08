"""User-controlled storage for explicitly saved local KIRIA conversations."""

from contextlib import closing
import sqlite3


def _turn(question, answer):
    if (not isinstance(question, str) or not question.strip() or len(question) > 300
            or not isinstance(answer, str) or not answer.strip() or len(answer) > 2000):
        raise ValueError("Pregunta o respuesta fuera de los límites de memoria.")
    return question, answer


class KiriaMemory:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1), name TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS developer_notes (
                id INTEGER PRIMARY KEY, kind TEXT NOT NULL, note TEXT NOT NULL
            )""")

    def save_developer_note(self, kind, note):
        if (kind not in ("tarea", "decisión") or not isinstance(note, str)
                or not note.strip() or len(note) > 500 or not note.isprintable()):
            raise ValueError("Guarda una tarea o decisión de hasta 500 caracteres en una línea.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO developer_notes(kind, note) VALUES (?, ?)", (kind, note.strip()))

    def developer_notes(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT id, kind, note FROM developer_notes ORDER BY id DESC LIMIT 50").fetchall()

    def profile_name(self):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT name FROM profile WHERE id = 1").fetchone()
        return row[0] if row else ""

    def save_profile_name(self, name):
        name = name.strip()
        if len(name) > 60 or any(not char.isprintable() for char in name):
            raise ValueError("El alias admite hasta 60 caracteres en una sola línea.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            if name:
                db.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (name,))
            else:
                db.execute("DELETE FROM profile WHERE id = 1")

    def edit(self, identifier, question, answer):
        question, answer = _turn(question, answer)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            changed = db.execute("UPDATE turns SET question=?, answer=? WHERE id=?", (question, answer, identifier))
            if not changed.rowcount:
                raise ValueError("El turno ya no está disponible.")

    def entries(self, limit=500):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT id, question, answer FROM turns ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def append(self, question, answer):
        self.import_turns([{"question": question, "answer": answer}])

    def import_turns(self, turns):
        if not isinstance(turns, list) or len(turns) > 500:
            raise ValueError("El archivo debe contener hasta 500 turnos.")
        valid = []
        for turn in turns:
            if not isinstance(turn, dict):
                raise ValueError("Turno de memoria inválido.")
            valid.append(_turn(turn.get("question"), turn.get("answer")))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM turns").fetchone()[0] + len(valid) > 500:
                raise ValueError("La memoria admite 500 turnos. Elimina alguno antes de guardar más.")
            db.executemany("INSERT INTO turns(question, answer) VALUES (?, ?)", valid)

    def delete(self, identifiers):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            db.executemany("DELETE FROM turns WHERE id = ?", [(identifier,) for identifier in identifiers])
