import unittest

from scripts.forge_runtime_lock import candidate_lock, cyclonedx, requirements


class RuntimeLockTests(unittest.TestCase):
    def report(self, url="https://files.pythonhosted.org/p/sample-1.2-py3-none-any.whl",
               digest="a" * 64):
        return {
            "environment": {"python_full_version": "3.13.17", "sys_platform": "win32",
                            "platform_machine": "AMD64"},
            "install": [{"metadata": {"name": "Sample", "version": "1.2",
                                       "license_expression": "MIT", "requires_dist": ["numpy"]},
                         "download_info": {"url": url, "archive_info": {"hashes": {"sha256": digest}}}}],
        }

    def test_pin_records_source_license_dependencies_and_unknown_audit(self):
        lock = candidate_lock([self.report()], "worker-1", "3.13.17")
        self.assertEqual(requirements(lock), "sample==1.2 --hash=sha256:" + "a" * 64 + "\n")
        item = lock["packages"][0]
        self.assertIsNone(item["advisories"])
        self.assertEqual(item["requires_dist"], ["numpy"])
        self.assertEqual(cyclonedx(lock)["components"][0]["licenses"], [{"license": {"name": "MIT"}}])

    def test_rejects_wrong_target_sources_missing_hashes_and_conflicts(self):
        with self.assertRaises(ValueError):
            candidate_lock([self.report()], "worker-1", "3.10.11")
        for report in (self.report("http://files.pythonhosted.org/sample.whl"),
                       self.report("https://other.example/sample.whl"), self.report(digest="")):
            with self.assertRaises(ValueError):
                candidate_lock([report], "worker-1", "3.13.17")
        with self.assertRaises(ValueError):
            candidate_lock([self.report(), self.report(digest="b" * 64)], "worker-1", "3.13.17")
