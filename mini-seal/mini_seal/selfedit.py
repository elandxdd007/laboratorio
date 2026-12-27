"""Self-edit prompt and parsing (SEAL knowledge-incorporation setting, "implications" format).

In SEAL the model reads a passage and writes "implications" of it; those generated lines
become its own fine-tuning data. The wording below is ours, modelled on the paper's description
(Zweiger et al., 2025, https://arxiv.org/abs/2506.10943).
"""
import re

SELF_EDIT_INSTRUCTION = (
    "Read the following passage and produce a list of implications derived directly or "
    "indirectly from its content. Each implication must be a complete, self-contained sentence "
    "that repeats the names, dates and numbers it refers to. Write one implication per line."
)

_BULLET = re.compile(r"^\s*(?:[-*\u2022]+|\(?\d{1,3}[.)])\s*")


def self_edit_user_message(title, passage):
    return f"{SELF_EDIT_INSTRUCTION}\n\nTitle: {title}\nPassage:\n{passage}"


def parse_self_edit(text, min_words=4, max_lines=20):
    """Turn the generated self-edit into a list of training sentences.

    Strips bullets / numbering, drops short or duplicate lines and headers ending in ':'.
    """
    lines = []
    seen = set()
    for raw in text.splitlines():
        line = _BULLET.sub("", raw).strip().strip("*").strip()
        if not line or line.endswith(":"):
            continue
        if len(line.split()) < min_words:
            continue
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        lines.append(line)
        if len(lines) >= max_lines:
            break
    return lines
