import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import AethryxStudio
from aethryx_tools import (
    answer_local_question,
    analyze_project_diagnostics,
    execute_tool,
    get_project_context,
)


class AethryxToolTests(unittest.TestCase):
    def test_local_question_uses_real_project_data_without_project_path(self):
        answer = answer_local_question("¿Qué piezas tiene mi avatar?", {
            "project_id": "private-project.aeth", "revision": "1",
            "scene_components": [{"node": "cabello", "faces": 12, "vertices": 8, "visible": True}],
        })
        self.assertEqual(answer["tool"], "analyze_project_diagnostics")
        self.assertIn("cabello", str(answer))
        self.assertNotIn("private-project.aeth", str(answer))

    def test_local_route_passes_no_prompt_arguments_and_rejects_unknown_queries(self):
        with patch("aethryx_tools.execute_tool", return_value={"status": "available"}) as execute:
            context = {}
            answer_local_question("¿Cuánta VRAM usa C:/privado.png?", context)
            execute.assert_called_once_with("get_hardware_snapshot", {}, context)
            execute.reset_mock()
            self.assertEqual(answer_local_question("Ejecuta PowerShell", context)["status"], "unavailable")
            self.assertEqual(answer_local_question("x" * 301, context)["status"], "unavailable")
            execute.assert_not_called()

    def test_local_diagnostic_distinguishes_indication_and_confirmed_cause(self):
        answer = answer_local_question("¿Por qué falla TripoSG?", {"last_worker_finding": "cuda_memory"})
        self.assertEqual(answer["code"], "cuda_memory")
        self.assertFalse(answer["confirmed_root_cause"])
        self.assertIn("action", answer)

    def test_worker_diagnostic_does_not_infer_root_cause(self):
        result = execute_tool("get_last_worker_diagnostic", {}, {"last_worker_finding": "cuda_memory"})
        self.assertEqual(result["code"], "cuda_memory")
        self.assertEqual(result["source"], "deterministic-local")
        self.assertFalse(result["confirmed_root_cause"])

    def test_reference_evidence_is_aggregate_and_local(self):
        view = {"image": "private.png", "projection": [[1]], "landmarks": [[3, 7]],
                "landmark_sources": {"1": "pose_detector", "2": "silhouette_inference", "3": "user_marked"},
                "reviewed_landmarks": [1, 2]}
        result = execute_tool("get_reference_evidence", {}, {"anatomy_setup": {
            "views": {"front": view}, "allow_inferred_depth": True}})
        self.assertEqual(result["views"]["front"], {"calibrated": True, "detected": 1, "inferred": 1,
                                                   "marked": 1, "reviewed": 2})
        self.assertNotIn("private.png", str(result))
        self.assertNotIn("landmarks", str(result))
        self.assertEqual(result["source"], "deterministic-local")

    def test_project_context_requires_identity(self):
        result = get_project_context({})
        self.assertEqual(result["status"], "unavailable")

    def test_diagnostics_use_real_project_state(self):
        context = {
            "project_id": "project-1",
            "revision": "4",
            "references": [],
            "mesh_stats": {"vertices": 2506, "faces": 5000},
            "model": "mesh.glb",
            "scene_components": [
                {"node": "body", "vertices": 2500, "faces": 4996, "visible": True},
                {"node": "hair-lock-01", "vertices": 6, "faces": 4, "visible": False},
            ],
        }
        result = analyze_project_diagnostics(context)
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["revision"], "4")
        self.assertTrue(any("2506 vertices" in finding for finding in result["findings"]))
        self.assertIn("Objetos reales en la escena: 2; visibles 1, ocultos 1.", result["findings"])
        self.assertTrue(any("hair-lock-01: 6 vertices, 4 caras, oculto." == finding
                            for finding in result["findings"]))
        authorized = get_project_context(context)["context"]
        self.assertEqual(authorized["scene_components"], context["scene_components"])

    def test_diagnostics_reject_malformed_component_entries(self):
        result = analyze_project_diagnostics({
            "project_id": "project-1",
            "revision": "5",
            "scene_components": [{"node": "body", "vertices": "unknown"}],
        })
        self.assertIn("Los datos de componentes de escena no tienen un formato válido.", result["findings"])

    def test_studio_passes_loaded_scene_nodes_to_kiria(self):
        studio = SimpleNamespace(
            project_path="project.aeth",
            reference_regions=[],
            model_stats={"vertices": 12, "faces": 8},
            current_model_path="avatar.glb",
            image_path=SimpleNamespace(get=lambda: "reference.png"),
            model_parts=[
                {"node": "body", "source_vertices": 8, "source_faces": 6},
                {"node": "hair-lock-01", "source_vertices": 4, "source_faces": 2},
            ],
            _hidden_component_nodes=lambda: ["hair-lock-01"],
        )
        context = AethryxStudio._kiria_context(studio)
        self.assertEqual(context["scene_components"], [
            {"node": "body", "vertices": 8, "faces": 6, "visible": True},
            {"node": "hair-lock-01", "vertices": 4, "faces": 2, "visible": False},
        ])

    def test_unregistered_tool_is_not_executed(self):
        result = execute_tool("shell", {}, {})
        self.assertEqual(result["status"], "unavailable")

    def test_write_permission_is_not_granted_by_default(self):
        result = execute_tool("validate_avatar", {}, {}, write_allowed=False)
        self.assertEqual(result["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
