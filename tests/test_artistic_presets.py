import json
import unittest
from unittest.mock import MagicMock
from scripts.artistic_controls import preset, apply_preset


class Presets(unittest.TestCase):
    def setUp(self):
        self.state = {"style": 2, "eyes": .7}
        self.owner = MagicMock()
        self.owner.__contains__.side_effect = self.state.__contains__
        self.owner.__getitem__.side_effect = self.state.__getitem__
        self.owner.__setitem__.side_effect = self.state.__setitem__
        self.owner.id_properties_ui.return_value.as_dict.return_value = dict(min=0, max=3)

    def test_roundtrip_partial(self):
        data = json.loads(json.dumps(preset(self.owner, ["eyes"])))
        self.state.update(style=1, eyes=.9)
        apply_preset(self.owner, data, self.state)
        self.assertEqual(self.state, dict(style=1, eyes=.7))

    def test_atomic_validation(self):
        for patch in (dict(style=True), dict(other=0), dict(style=4),
                      dict(style=1.5), dict(eyes=float("nan"))):
            with self.assertRaises((KeyError, ValueError)):
                apply_preset(self.owner, dict(version=2, channels={"eyes": .2, **patch}), self.state)
            self.assertEqual(self.state, dict(style=2, eyes=.7))
