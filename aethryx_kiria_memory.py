"""User-controlled storage for explicitly saved local KIRIA conversations."""

from contextlib import closing
import sqlite3


class KiriaMemory:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL
            )""")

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
            question, answer = turn.get("question"), turn.get("answer")
            if (not isinstance(question, str) or not question.strip() or len(question) > 300
                    or not isinstance(answer, str) or not answer.strip() or len(answer) > 2000):
                raise ValueError("Pregunta o respuesta fuera de los límites de memoria.")
            valid.append((question, answer))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM turns").fetchone()[0] + len(valid) > 500:
                raise ValueError("La memoria admite 500 turnos. Elimina alguno antes de guardar más.")
            db.executemany("INSERT INTO turns(question, answer) VALUES (?, ?)", valid)

    def delete(self, identifiers):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            db.executemany("DELETE FROM turns WHERE id = ?", [(identifier,) for identifier in identifiers])
