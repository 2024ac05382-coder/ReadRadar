"""Input and output validation (L1-L3 controlled outputs)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .catalogue import Catalogue
from .index import Hit


@dataclass
class InputCheck:
    ok: bool
    cleaned: str = ""
    error: str | None = None
    code: str | None = None


def validate_input(text: str | None, max_chars: int) -> InputCheck:
    if text is None:
        return InputCheck(False, error="I didn't receive any text. Please type a request.", code="EMPTY")
    # strip control characters, keep normal punctuation and unicode letters
    cleaned = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C" or ch in "\t ")
    cleaned = cleaned.strip()
    if not cleaned:
        return InputCheck(False, error="Your message was empty. Try something like "
                                       "'a gripping mystery set in a small town'.", code="EMPTY")
    if len(cleaned) > max_chars:
        return InputCheck(False, error=f"That message is {len(cleaned)} characters long; please keep requests "
                                       f"under {max_chars} characters.", code="TOO_LONG")
    if not re.search(r"[A-Za-z0-9]", cleaned):
        return InputCheck(False, error="I couldn't find any words in that message. "
                                       "Please describe the kind of book you want.", code="NO_TEXT")
    return InputCheck(True, cleaned=cleaned)


def validate_hits(hits: list[Hit], catalogue: Catalogue, k: int,
                  blocked_genres: set[str], blocked_authors: set[str]) -> tuple[list[Hit], list[str]]:
    """Guarantees every recommendation is a real catalogue entry, unique, not blocked, and at most k.
    Returns (clean_hits, problems) so problems can be logged."""
    clean, seen, problems = [], set(), []
    for h in hits:
        bid = h.book.book_id
        if bid not in catalogue.by_id:
            problems.append(f"unknown id {bid}")
            continue
        if bid in seen:
            problems.append(f"duplicate {bid}")
            continue
        if h.book.genre in blocked_genres or h.book.author in blocked_authors:
            problems.append(f"blocked {bid}")
            continue
        if not (-1.01 <= h.score <= 1.01):
            problems.append(f"score out of range {bid}={h.score}")
            continue
        seen.add(bid)
        clean.append(h)
    return clean[:k], problems
