"""Text normalization utilities that preserve technical programming tokens."""

from __future__ import annotations

import html
import re
import unicodedata

# Preserve technical punctuation (+, #, ., /, -) inside tokens while stripping stray noise
_WHITESPACE_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Optional PII redaction patterns for safe logging / privacy preprocessing
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)")


def normalize_text(
    text: str,
    *,
    preserve_newlines: bool = True,
    lowercase: bool = False,
    redact_pii: bool = False,
) -> str:
    """Normalize raw resume or job description text without destroying tech terms.

    Preserves tokens such as C++, C#, .NET, ASP.NET, Node.js, Next.js, Scikit-learn,
    and CI/CD while normalizing Unicode forms, HTML entities, and whitespace.
    """
    if not isinstance(text, str):
        return ""

    cleaned = html.unescape(text)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = unicodedata.normalize("NFKC", cleaned)
    cleaned = cleaned.replace("\u00a0", " ").replace("\u200b", "")
    cleaned = _CONTROL_CHARS_RE.sub(" ", cleaned)

    # Normalize fancy bullets and dashes to ASCII equivalents
    cleaned = (
        cleaned.replace("\u2022", "- ")
        .replace("\u25cf", "- ")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )

    if redact_pii:
        cleaned = _EMAIL_RE.sub("[EMAIL]", cleaned)
        cleaned = _PHONE_RE.sub("[PHONE]", cleaned)

    if preserve_newlines:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
        cleaned = "\n".join(lines)
        cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()
    else:
        cleaned = _WHITESPACE_RE.sub(" ", cleaned.replace("\n", " ")).strip()

    if lowercase:
        cleaned = cleaned.lower()

    return cleaned
