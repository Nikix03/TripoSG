import unittest
from unittest.mock import patch

from scripts.forge_inventory import runtime_inventory


class ForgeInventoryTests(unittest.TestCase):
    def test_inventory_keeps_personal_data_outside_installation(self):
        with patch("scripts.forge_inventory.distributions", return_value=[]):
            result = runtime_inventory("0.1.0-prealpha.1")
        layout = result["layout"]
        for category in ("models", "projects", "cache", "settings", "logs"):
            self.assertNotIn("{install}", layout[category])
        self.assertEqual(result["redistribution_review"], "pending")

    def test_inventory_requires_version(self):
        with self.assertRaises(ValueError):
            runtime_inventory("develop")
