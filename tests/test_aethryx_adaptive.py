import unittest
from unittest.mock import Mock

from aethryx_adaptive import RESOURCE_PRESETS, ResourcePolicy, _worker_memory, configure_cuda_worker
from pathlib import Path

from aethryx_adaptive import (
    HardwareSnapshot,
    build_adaptive_plan,
    closest_profile_target,
)


class AdaptiveEngineTests(unittest.TestCase):
    def test_worker_memory_keeps_unavailable_distinct_and_counts_children(self):
        self.assertEqual(_worker_memory("10, 30\n11, 20\n12, 90", {10, 11}), 50)
        self.assertIsNone(_worker_memory("10, N/A\n11, 20", {10, 11}))
        self.assertIsNone(_worker_memory("12, 90", {10, 11}))

    def test_profile_targets_cover_supported_tiers(self):
        self.assertEqual(
            [closest_profile_target(vram) for vram in (4, 6, 8, 12, 16, 24)],
            [4, 6, 8, 12, 16, 24],
        )

    def test_12_gib_triposg_profile_uses_fp16_without_offload(self):
        hardware = HardwareSnapshot(32, 12.2, 20, "RTX 5070", 500)
        plan = build_adaptive_plan(hardware)
        self.assertEqual(plan.profile.target_vram_gib, 12)
        self.assertEqual(plan.profile.dtype, "fp16")
        self.assertFalse(plan.profile.cpu_offload)
        self.assertTrue(plan.profile.quality_priority)

    def test_low_ram_enables_basic_edit_mode(self):
        hardware = HardwareSnapshot(6, 8, 8, "Test GPU", 100)
        plan = build_adaptive_plan(hardware)
        self.assertTrue(plan.profile.basic_edit_mode)
        self.assertFalse(plan.profile.generation_enabled)

    def test_triposg_quantization_is_not_claimed_as_supported(self):
        hardware = HardwareSnapshot(32, 12, 20, "RTX 5070", 500)
        plan = build_adaptive_plan(hardware, engine_id="triposg")
        self.assertEqual(plan.profile.quantization, "none")

    def test_no_gpu_falls_back_to_safe_profile(self):
        hardware = HardwareSnapshot(16, None, 8, None, 100)
        plan = build_adaptive_plan(hardware)
        self.assertEqual(plan.profile.target_vram_gib, 4)
        self.assertEqual(plan.profile.dtype, "fp32")

    def test_generation_script_contains_real_adaptive_and_isnet_flags(self):
        script = (
            Path(__file__).resolve().parents[1]
            / "scripts"
            / "inference_triposg.py"
        ).read_text(encoding="utf-8")
        self.assertIn("--adaptive-profile", script)
        self.assertIn("--skip-background-removal", script)
        self.assertIn("enable_model_cpu_offload", script)
        self.assertIn("OutOfMemoryError", script)


if __name__ == "__main__":
    unittest.main()

class ResourceBudgetTests(unittest.TestCase):
    def test_cuda_budget_respects_available_memory_and_reserve(self):
        torch = Mock()
        gib = 1024**3
        torch.cuda.current_device.return_value = 0
        torch.cuda.mem_get_info.return_value = (7 * gib, 12 * gib)
        limits = configure_cuda_worker(torch, "cuda", budget_gib=8, reserve_gib=2)
        self.assertEqual(limits["allocator_ceiling_mib"], 5 * 1024)
        torch.cuda.set_per_process_memory_fraction.assert_called_once_with(5 / 12, 0)

    def test_cuda_budget_rejects_insufficient_headroom(self):
        torch = Mock()
        torch.cuda.mem_get_info.return_value = (1024**3, 12 * 1024**3)
        with self.assertRaises(ValueError):
            configure_cuda_worker(torch, "cuda", budget_gib=4, reserve_gib=1)
        torch.cuda.set_per_process_memory_fraction.assert_not_called()

    def test_worker_policy_overrides_only_child_configuration(self):
        original = {"KEEP": "on", "OMP_NUM_THREADS": "8"}
        child = RESOURCE_PRESETS["eco"].worker_environment(original)
        self.assertEqual(child["OMP_NUM_THREADS"], "2")
        self.assertEqual(child["AETHRYX_CUDA_BUDGET_GIB"], "4")
        self.assertEqual(child["KEEP"], "on")
        self.assertEqual(original["OMP_NUM_THREADS"], "8")
        with self.assertRaises(ValueError):
            ResourcePolicy(8, 1, 0, 4)
