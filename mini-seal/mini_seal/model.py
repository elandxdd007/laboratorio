"""Model loading, question answering, self-edit generation and per-passage LoRA fine-tuning."""
import random

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

from .selfedit import self_edit_user_message

QA_SYSTEM = "You are a helpful assistant. Answer the question with a short phrase only, no explanation."
LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def pick_device():
    return "cuda" if torch.cuda.is_available() else "cpu"


# Exact Hugging Face Hub commits used for the published results (models are only downloaded at these revisions).
MODEL_REVISIONS = {
    "Qwen/Qwen2.5-0.5B-Instruct": "7ae557604adf67be50417f59c2c2f167def9a775",
    "Qwen/Qwen2.5-1.5B-Instruct": "989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
}


def load_model(name, device, dtype="float32", revision=None):
    revision = revision or MODEL_REVISIONS.get(name)
    tok = AutoTokenizer.from_pretrained(name, revision=revision)  # nosec B615: pinned in MODEL_REVISIONS
    # float32 everywhere: 0.5B params = ~2 GB, fits the 6 GB GPU and keeps CPU and GPU runs comparable.
    # 1.5B in float32 (~6 GB) does not fit the 6 GB GPU: use --dtype bfloat16 for it (LoRA adapters stay float32).
    model = AutoModelForCausalLM.from_pretrained(name, revision=revision,  # nosec B615: pinned
                                                 dtype=getattr(torch, dtype)).to(device)
    model.eval()
    return tok, model


def _chat(tok, system, user):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": user})
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def qa_prompt(tok, question, passage=None):
    if passage is None:
        user = f"Question: {question}"
    else:
        user = f"Passage:\n{passage}\n\nQuestion: {question}"
    return _chat(tok, QA_SYSTEM, user)


@torch.no_grad()
def generate(tok, model, prompt, max_new_tokens=32, sample=False, temperature=0.7, top_p=0.9):
    cfg = GenerationConfig(
        max_new_tokens=max_new_tokens,
        do_sample=sample,
        temperature=temperature if sample else 1.0,
        top_p=top_p if sample else 1.0,
        top_k=0 if sample else 50,
        repetition_penalty=1.0,
        pad_token_id=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id,
        eos_token_id=model.generation_config.eos_token_id,
    )
    enc = tok(prompt, return_tensors="pt").to(model.device)
    out = model.generate(**enc, generation_config=cfg)
    return tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def answer_questions(tok, model, questions, passage=None):
    """Greedy short answers. passage=None means closed-book."""
    return [generate(tok, model, qa_prompt(tok, q["question"], passage)) for q in questions]


def write_self_edit(tok, model, title, passage, seed, max_new_tokens=320):
    torch.manual_seed(seed)
    prompt = _chat(tok, None, self_edit_user_message(title, passage))
    return generate(tok, model, prompt, max_new_tokens=max_new_tokens, sample=True)


@torch.no_grad()
def fingerprint(tok, model, text="The quick brown fox jumps over the lazy dog."):
    """Loss on a fixed sentence; used to check the base model is restored after each LoRA run."""
    enc = tok(text, return_tensors="pt").to(model.device)
    return float(model(**enc, labels=enc["input_ids"]).loss)


def train_lora(tok, model, texts, epochs=5, lr=1e-3, rank=16, alpha=32, seed=0, max_length=512,
               max_grad_norm=1.0):
    """Fine-tune fresh LoRA adapters on `texts` (plain causal-LM loss, batch size 1).

    Returns (peft_model, losses). Call restore_base(peft_model) afterwards to get the clean base back.
    """
    from peft import LoraConfig, get_peft_model

    torch.manual_seed(seed)
    cfg = LoraConfig(r=rank, lora_alpha=alpha, lora_dropout=0.0, target_modules=LORA_TARGETS,
                     task_type="CAUSAL_LM")
    peft_model = get_peft_model(model, cfg)
    peft_model.train()
    params = [p for p in peft_model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    rng = random.Random(seed)
    losses = []
    device = next(peft_model.parameters()).device
    for _ in range(epochs):
        order = list(range(len(texts)))
        rng.shuffle(order)
        for i in order:
            enc = tok(texts[i] + tok.eos_token, return_tensors="pt", truncation=True,
                      max_length=max_length).to(device)
            out = peft_model(**enc, labels=enc["input_ids"])
            out.loss.backward()
            if max_grad_norm:  # 0 disables clipping
                torch.nn.utils.clip_grad_norm_(params, max_grad_norm)
            opt.step()
            opt.zero_grad(set_to_none=True)
            losses.append(round(out.loss.detach().item(), 4))
    peft_model.eval()
    return peft_model, losses


def restore_base(peft_model):
    """Remove the LoRA layers without merging them; returns the untouched base model."""
    base = peft_model.unload()
    if hasattr(base, "peft_config"):
        del base.peft_config
    base.eval()
    return base


def self_edit_prompt(tok, title, passage):
    """Chat prompt used to ask the model for a self-edit (same text for C and E)."""
    return _chat(tok, None, self_edit_user_message(title, passage))


def sft_example(prompt_ids, completion_ids, max_length=1024):
    """Input ids and labels for one writer-SFT example: the loss is on the completion only (prompt -> -100)."""
    ids = (list(prompt_ids) + list(completion_ids))[:max_length]
    labels = ([-100] * len(prompt_ids) + list(completion_ids))[:max_length]
    return ids, labels


def train_generator_sft(tok, model, pairs, epochs=2, lr=3e-4, rank=16, alpha=32, seed=0, max_length=1024,
                        max_grad_norm=1.0):
    """ReST-EM step: supervised fine-tuning of the self-edit *writer* on (prompt, kept self-edit) pairs.

    The loss is computed on the self-edit tokens only (prompt tokens are masked with -100). The LoRA adapters
    are merged into the weights, so the returned model is a new, permanently updated generator.
    Returns (merged_model, losses).
    """
    from peft import LoraConfig, get_peft_model

    torch.manual_seed(seed)
    cfg = LoraConfig(r=rank, lora_alpha=alpha, lora_dropout=0.0, target_modules=LORA_TARGETS,
                     task_type="CAUSAL_LM")
    peft_model = get_peft_model(model, cfg)
    peft_model.train()
    params = [p for p in peft_model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    rng = random.Random(seed)
    device = next(peft_model.parameters()).device
    losses = []
    for _ in range(epochs):
        order = list(range(len(pairs)))
        rng.shuffle(order)
        for i in order:
            prompt, completion = pairs[i]
            p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
            c_ids = tok(completion + tok.eos_token, add_special_tokens=False)["input_ids"]
            ids, labels = sft_example(p_ids, c_ids, max_length)
            input_ids = torch.tensor([ids], device=device)
            out = peft_model(input_ids=input_ids, labels=torch.tensor([labels], device=device))
            out.loss.backward()
            if max_grad_norm:
                torch.nn.utils.clip_grad_norm_(params, max_grad_norm)
            opt.step()
            opt.zero_grad(set_to_none=True)
            losses.append(round(out.loss.detach().item(), 4))
    merged = peft_model.merge_and_unload()
    if hasattr(merged, "peft_config"):
        del merged.peft_config
    merged.eval()
    return merged, losses
