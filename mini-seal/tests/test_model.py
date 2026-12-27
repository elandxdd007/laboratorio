"""model.py tests on a tiny randomly initialised Qwen2 model: no download, CPU only, a few seconds."""
import unittest

try:
    import torch
    from transformers import BatchEncoding, Qwen2Config, Qwen2ForCausalLM

    from mini_seal import model as M
    HAVE_TORCH = True
except ImportError:  # the other test files do not need torch
    HAVE_TORCH = False


class TinyTokenizer:
    """Byte-level stand-in for a Hugging Face tokenizer (only what model.py uses)."""
    eos_token = "\x03"
    eos_token_id = 3
    pad_token_id = 0

    def __call__(self, text, return_tensors=None, truncation=False, max_length=None, add_special_tokens=True):
        ids = [b % 61 + 3 for b in text.encode("utf-8")]
        if truncation and max_length:
            ids = ids[:max_length]
        if return_tensors == "pt":
            t = torch.tensor([ids])
            return BatchEncoding({"input_ids": t, "attention_mask": torch.ones_like(t)})
        return {"input_ids": ids}


def tiny_model():
    torch.manual_seed(0)
    cfg = Qwen2Config(vocab_size=64, hidden_size=32, intermediate_size=64, num_hidden_layers=1,
                      num_attention_heads=2, num_key_value_heads=1, max_position_embeddings=256)
    return Qwen2ForCausalLM(cfg).eval()


@unittest.skipUnless(HAVE_TORCH, "torch/transformers not installed")
class TestModel(unittest.TestCase):
    def setUp(self):
        self.tok = TinyTokenizer()
        self.model = tiny_model()
        self.before = {k: v.clone() for k, v in self.model.state_dict().items()}

    def test_lora_training_then_restore_gives_back_the_exact_base(self):
        fp0 = M.fingerprint(self.tok, self.model)
        peft_model, losses = M.train_lora(self.tok, self.model, ["The Broncos won.", "Levi's Stadium."],
                                          epochs=3, lr=1e-2, rank=4, alpha=8, max_grad_norm=0)
        self.assertEqual(len(losses), 6)  # epochs x texts, batch size 1
        self.assertNotAlmostEqual(M.fingerprint(self.tok, peft_model), fp0, places=6)  # adapters change the model
        base = M.restore_base(peft_model)
        self.assertFalse(hasattr(base, "peft_config"))
        after = base.state_dict()
        self.assertEqual(set(after), set(self.before))  # no LoRA tensors left behind
        for k, v in self.before.items():
            self.assertTrue(torch.equal(after[k], v), k)
        self.assertEqual(M.fingerprint(self.tok, base), fp0)

    def test_writer_sft_changes_the_weights_permanently(self):
        merged, losses = M.train_generator_sft(self.tok, self.model, [("Write: ", "an implication.")],
                                               epochs=2, lr=1e-2, rank=4, alpha=8)
        self.assertEqual(len(losses), 2)
        self.assertFalse(hasattr(merged, "peft_config"))
        after = merged.state_dict()
        self.assertEqual(set(after), set(self.before))  # adapters merged into the original tensors
        self.assertTrue(any(not torch.equal(after[k], v) for k, v in self.before.items()))


@unittest.skipUnless(HAVE_TORCH, "torch/transformers not installed")
class TestSftExample(unittest.TestCase):
    def test_prompt_tokens_are_masked(self):
        ids, labels = M.sft_example([1, 2, 3], [7, 8])
        self.assertEqual(ids, [1, 2, 3, 7, 8])
        self.assertEqual(labels, [-100, -100, -100, 7, 8])

    def test_truncation_keeps_alignment(self):
        ids, labels = M.sft_example([1, 2, 3], [7, 8], max_length=4)
        self.assertEqual(ids, [1, 2, 3, 7])
        self.assertEqual(labels, [-100, -100, -100, 7])


@unittest.skipUnless(HAVE_TORCH, "torch/transformers not installed")
class TestRevisionsArePinned(unittest.TestCase):
    def test_full_commit_hashes(self):
        from mini_seal.data import SQUAD_REVISION
        for rev in list(M.MODEL_REVISIONS.values()) + [SQUAD_REVISION]:
            self.assertRegex(rev, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
