import re


def clean_resume_text(text: str) -> str:
    normalized = text.replace("\x00", " ").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()
