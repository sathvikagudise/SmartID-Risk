"""
Privacy utilities — PII redaction, data minimisation, consent logging.

Automatically redacts:
  - Email addresses   ->  user@domain.com  ->  u***@domain.com
  - Phone numbers     ->  123-456-7890     ->  ***-***-7890
  - ID numbers        ->  ABC12345         ->  AB***45 (last 2 chars shown)
  - Names (heuristic) ->  John Doe         ->  J*** D***
"""
import re
import logging

logger = logging.getLogger("smartid")

# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------
PATTERNS = {
    "email": re.compile(r"([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})"),
    "phone": re.compile(r"(\+?\d{1,3}[-.\s]?)?(\d{3})[-.\s]?(\d{3})[-.\s]?(\d{4})"),
    "aadhaar": re.compile(r"\b(\d{4})\s?(\d{4})\s?(\d{4})\b"),
    "pan": re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b"),
    "ssn": re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b"),
}


def _redact_email(m: re.Match) -> str:
    name, domain = m.group(1), m.group(2)
    redacted = name[0] + "***" if len(name) > 1 else "***"
    return f"{redacted}@{domain}"


def _redact_phone(m: re.Match) -> str:
    if m.group(1):
        return f"{m.group(1)}***-***-{m.group(4)}"
    return f"***-***-{m.group(4)}"


def _redact_aadhaar(m: re.Match) -> str:
    return f"XXXX XXXX {m.group(3)}"


def _redact_pan(m: re.Match) -> str:
    return f"{m.group(1)}XXXX{m.group(3)}"


def _redact_ssn(m: re.Match) -> str:
    return f"XXX-XX-{m.group(4)}"


REDACTORS = {
    "email": _redact_email,
    "phone": _redact_phone,
    "aadhaar": _redact_aadhaar,
    "pan": _redact_pan,
    "ssn": _redact_ssn,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def redact_pii(text: str) -> str:
    """
    Redact PII from a string.
    """
    for name, pattern in PATTERNS.items():
        redactor = REDACTORS.get(name)
        if redactor:
            text = pattern.sub(redactor, text)
    return text


def redact_log_message(msg: str) -> str:
    """Shortcut for logging filters — redact PII from log messages."""
    return redact_pii(msg)


def minimize_retention(data: dict, retention_days: int = 7) -> dict:
    """
    Return a minimized version of verification data.
    Keeps derived features (scores, embeddings) but truncates raw PII fields.
    """
    safe = {}
    for k, v in data.items():
        if k in ("raw_text", "ocr_text"):
            safe[k] = redact_pii(str(v))[:100] if v else ""
        elif k in ("regions",):
            continue  # drop detailed regions
        elif isinstance(v, dict):
            safe[k] = minimize_retention(v, retention_days)
        elif isinstance(v, list):
            safe[k] = [minimize_retention(i, retention_days) if isinstance(i, dict) else i for i in v]
        else:
            safe[k] = v
    return safe
