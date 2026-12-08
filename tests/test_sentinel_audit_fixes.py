from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
import trimesh

import aethryx_adaptive
import aethryx_kiria_developer
import aethryx_kiria_local
import aethryx_modular
import aethryx_runtime
from character_sheet_dialog import CharacterSheetDialog
from jobs_dialog import JobsDialog


class SentinelAuditFixesTests(unittest.TestCase):
    def test_character_sheet_buttons_stay_visible_on_compact_height(self):
        with TemporaryDirectory() as tmp:
            image = Path(tmp) / "sheet.png"
            Image.new("RGB", (600, 900), "#ffffff").save(image)
            root = tk.Tk()
            root.withdraw()
            dialog = None
            try:
                dialog = CharacterSheetDialog(root, str(image), [])
                dialog.geometry("960x620")
                dialog.update()
                apply_btn = next(
                    child for frame in dialog.winfo_children()
                    for child in frame.winfo_children()
                    if isinstance(child, tk.Widget) and child.winfo_class() == "TButton"
                    and str(child.cget("text")) == "Aplicar regiones"
                )
                self.assertGreater(apply_btn.winfo_height(), 0)
                self.assertLessEqual(apply_btn.winfo_y() + apply_btn.winfo_height(), dialog.winfo_height() + 2)
            finally:
                if dialog is not None and dialog.winfo_exists():
                    dialog.destroy()
                root.destroy()

    def test_git_discovery_works_without_git_in_path(self):
        with patch("aethryx_runtime.shutil.which", return_value=None):
            found = aethryx_runtime.find_git_executable()
            # On Windows stations with Git/VS installed it resolves a concrete executable rather than failing.
            if found is not None:
                self.assertTrue(Path(found).is_file())
        with patch("aethryx_kiria_developer.find_git_executable", return_value=r"C:\MockGit\git.exe"), \
             patch("aethryx_kiria_developer.run_worker_checked", return_value=b"README.md\0") as worker:
            files = list(aethryx_kiria_developer._tracked_sources(Path(__file__).resolve().parents[1]))
            self.assertEqual(worker.call_args.args[0][0], r"C:\MockGit\git.exe")
            self.assertEqual([rel for rel, _ in files], ["README.md"])

    def test_unload_models_triggers_gc_before_cuda_cache_clear(self):
        calls = []
        with patch("aethryx_adaptive.gc.collect", side_effect=lambda: calls.append("gc")), \
             patch("aethryx_adaptive.clear_cuda_memory", side_effect=lambda: calls.append("cuda")):
            aethryx_adaptive.unload_models(object(), None)
        self.assertEqual(calls, ["gc", "cuda"])

    def test_trunk_slice_records_warning_instead_of_swallowing_silently(self):
        mesh = trimesh.creation.box()
        with patch("aethryx_rig.humanoid_skeleton", side_effect=RuntimeError("mock")):
            returned = aethryx_modular._trunk_slice_mesh(mesh)
        self.assertIs(returned, mesh)
        self.assertIn("trunk_slice_fallback: RuntimeError", mesh.metadata.get("aethryx_warnings", []))

    def test_report_callback_exception_logs_traceback_and_notifies_user(self):
        import app
        logs = []
        status = SimpleNamespace(set=lambda msg: logs.append(("status", msg)))
        fake_studio = SimpleNamespace(
            append_log=lambda text, level="INFO": logs.append((level, text)),
            status=status,
        )
        try:
            raise ValueError("Fallo de prueba UI")
        except ValueError as exc:
            import sys
            _, val, tb = sys.exc_info()
            with patch("app.messagebox.showerror") as showerr:
                app.AethryxStudio.report_callback_exception(fake_studio, ValueError, val, tb)
        showerr.assert_called_once()
        self.assertTrue(any(lvl == "ERROR" and "Fallo de prueba UI" in txt for lvl, txt in logs))

    def test_kiria_local_validates_device_and_passes_npu_cache_env(self):
        with self.assertRaises(ValueError):
            aethryx_kiria_local.generate_local("hola", {}, [], Event(), device="GPU")

        class FakeProc:
            returncode = 0
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def communicate(self, *_args, **_kwargs):
                return ('{"device": "NPU", "text": "OK"}', "")
            def poll(self):
                return 0

        with patch("aethryx_kiria_local.local_ready", return_value=True), \
             patch("aethryx_kiria_local.subprocess.Popen", return_value=FakeProc()) as popen:
            res = aethryx_kiria_local.generate_local("hola", {}, [], Event(), device="npu")
        self.assertEqual(res["device"], "NPU")
        self.assertIn("AETHRYX_OPENVINO_KIRIA_CACHE", popen.call_args.kwargs["env"])

    def test_prepare_neural_handles_missing_views_dir_or_existing_mesh(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            glb = root / "out" / "mesh" / "review-native.glb"
            glb.parent.mkdir(parents=True)
            glb.write_bytes(b"glTF")
            img = root / "front.png"
            img.write_bytes(b"PNG")
            called = []
            studio = SimpleNamespace(
                _workspace_available=lambda: True,
                _oneclick_mesh_avatar=lambda *a, **kw: called.append((a, kw)),
            )
            fake_self = SimpleNamespace(
                studio=studio,
                selected=lambda: {
                    "status": "accepted",
                    "result": str(glb),
                    "parameters": {"engine": "genesis_neural", "images": [str(img)]},
                },
            )
            JobsDialog.prepare_neural(fake_self)
            self.assertEqual(len(called), 1)
            self.assertEqual(called[0][1]["geometry_source"], "charactergen")
            self.assertEqual(called[0][1]["saved_front"], (str(img), False))
            self.assertTrue(called[0][1]["reuse_saved_front"])


if __name__ == "__main__":
    unittest.main()
