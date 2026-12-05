from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aethryx_kiria_memory import KiriaMemory


class KiriaMemoryTests(unittest.TestCase):
    def test_reopen_import_atomically_and_delete_individual_turn(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "memory.sqlite3"
            KiriaMemory(path).append("¿Qué falta?", "Validar en Unity.")
            reopened = KiriaMemory(path)
            turn_id, question, answer = reopened.entries()[0]
            self.assertEqual((question, answer), ("¿Qué falta?", "Validar en Unity."))
            valid = {"question": "¿Qué motor?", "answer": "CharacterGen."}
            with self.assertRaises(ValueError):
                reopened.import_turns([valid, {"question": "", "answer": "inválido"}])
            self.assertEqual(len(reopened.entries()), 1)
            reopened.import_turns([valid])
            reopened.delete([turn_id])
            self.assertEqual([(q, a) for _, q, a in KiriaMemory(path).entries()],
                             [(valid["question"], valid["answer"])])

    def test_edits_turn_and_persists_removable_alias(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "memory.sqlite3"
            store = KiriaMemory(path)
            store.append("Pregunta", "Antes")
            store.edit(store.entries()[0][0], "Pregunta", "Después")
            store.save_profile_name("Operador")
            reopened = KiriaMemory(path)
            self.assertEqual(reopened.entries()[0][2], "Después")
            self.assertEqual(reopened.profile_name(), "Operador")
            reopened.save_profile_name("")
            self.assertEqual(KiriaMemory(path).profile_name(), "")
