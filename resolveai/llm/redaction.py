"""Remove common credential shapes before prompts and checkpoints."""
import re

SECRET = re.compile(
    r"\b(?:Bearer\s+\S+|(?:sk-|hf_|ghp_|github_pat_|AKIA)[A-Za-z0-9_-]{8,})"
    r"|(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])"
    r"|\b(?:password|pin|verification code|resume code|api key)\s*[:=]\s*\S+"
    r"|(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)", re.I
)


def redact_input(text, resume_code):
    return SECRET.sub("[redacted]", text.replace(resume_code, "[redacted]"))
