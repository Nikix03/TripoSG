import unittest

from scripts.inference_triposr import adapt_vit_checkpoint


class TripoSRCompatibilityTests(unittest.TestCase):
    def test_adapts_only_known_vit_keys_and_preserves_existing_mapping(self):
        old = "image_tokenizer.model.encoder.layer.0.attention.attention.query.weight"
        new = "image_tokenizer.model.layers.0.attention.q_proj.weight"
        state = {old: object(), "unknown": object()}
        self.assertEqual(adapt_vit_checkpoint(state, {old}), state)
        self.assertEqual(adapt_vit_checkpoint(state, {new}), {new: state[old], "unknown": state["unknown"]})
        with self.assertRaises(ValueError):
            adapt_vit_checkpoint({**state, new: object()}, {new})
