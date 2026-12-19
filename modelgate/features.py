"""Bound the input first. Share one feature pipeline across train and serve."""

import re

MAX_CHARS = 240
MAX_WORDS = 40
COMMON = frozenset(
    "the and for my after can to is has this how please me need was in of have an".split()
)


class BadText(ValueError):
    """The input is outside the supported language or size limits."""


def extract(text: str) -> tuple[str, ...]:
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_CHARS:
        raise BadText
    if not text.isascii() or not text.isprintable():
        raise BadText
    parts = text.lower().split()
    if not 1 <= len(parts) <= MAX_WORDS:
        raise BadText

    # Drop entire whitespace-separated chunks with contact or ID indicators.
    # This heuristic cannot detect names or all personal data.
    safe = (
        part
        for part in parts
        if "@" not in part
        and "://" not in part
        and "www." not in part
        and not any(char.isdigit() for char in part)
    )
    words = re.findall(r"[a-z]+", " ".join(safe))
    return tuple(word for word in words if 2 <= len(word) <= 24 and word not in COMMON)
