from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aethryx_hub import studio_command
from studio_project import save_project


class HubTests(unittest.TestCase):
    def test_unicode_project_launch_arguments_and_exclusive_creation(self):
        with TemporaryDirectory() as folder:
            directory = Path(folder).resolve() / "Studio ágil"
            directory.mkdir()
            executable = directory / "AETHRYXStudio.exe"
            executable.touch()
            path = directory / "Proyecto ñ.aeth"
            settings = dict(image="", model=None, output="", steps=20, faces=-1, seed=42, guidance=7)
            save_project(path, **settings, overwrite=False)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                save_project(path, **{**settings, "steps": 30}, overwrite=False)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(studio_command(executable, path), [str(executable), "--project", str(path)])
