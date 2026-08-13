from __future__ import annotations


def strip_code_fence(text: str) -> str:
    """LLMs sometimes wrap generated source in ```lang fences despite instructions not to."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return text.strip() + "\n"
