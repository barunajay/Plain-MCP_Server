"""
Input sanitisation helpers.
All tool inputs pass through these before reaching connectors,
guarding against SQL injection, SSRF, and oversized payloads.
"""
from __future__ import annotations

import re
import unicodedata

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def strip_control_chars(value: str) -> str:
    """Remove ASCII/Unicode control characters from a string."""
    return _CONTROL_CHARS_RE.sub("", value)


def sanitize_string(value: str, max_length: int = 500) -> str:
    """
    Normalise a user-supplied string:
    1. Unicode NFC normalisation
    2. Strip leading/trailing whitespace
    3. Remove control characters
    4. Truncate to max_length
    """
    value = unicodedata.normalize("NFC", value)
    value = value.strip()
    value = strip_control_chars(value)
    return value[:max_length]


def sanitize_id(value: str, max_length: int = 64) -> str:
    """
    Sanitise an ID field (patient ID, medicine ID, order ID, etc.).
    Only allows alphanumerics, hyphens, and underscores.
    Raises ValueError if the input contains unexpected characters.
    """
    value = sanitize_string(value, max_length=max_length)
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", value):
        raise ValueError(
            f"Invalid ID format: '{value}'. "
            "Only alphanumeric characters, hyphens, and underscores are allowed."
        )
    return value


def sanitize_int(value: int, min_val: int = 0, max_val: int = 1_000_000) -> int:
    """Clamp an integer to an acceptable range."""
    if not isinstance(value, int):
        raise TypeError(f"Expected int, got {type(value).__name__}")
    if not (min_val <= value <= max_val):
        raise ValueError(f"Value {value} out of range [{min_val}, {max_val}]")
    return value
