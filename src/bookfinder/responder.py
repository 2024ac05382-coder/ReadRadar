"""Response generation with fixed templates (controlled output, no free-form generation).

Templates guarantee the bot only ever states facts that exist in the catalogue or in memory,
so there is nothing to hallucinate. Each recommendation carries a short "why" explanation.
"""
from __future__ import annotations

import re

from .catalogue import Book
from .index import Hit
from .memory import Profile
from .nlu import STOPWORDS

HELP = (
    "I can find books in our catalogue by meaning, not just keywords. Try:\n"
    "  - 'a slow-burn story about first contact with aliens'\n"
    "  - 'only ones after 2020' / 'not horror' / 'shorter please' (refine the last search)\n"
    "  - 'more' (next results), 'tell me about the second one' (details)\n"
    "  - 'I love fantasy' / 'my favourite author is Anjali Menon' (I'll remember this)\n"
    "  - 'what do you remember about me?' / 'forget my preferences'\n"
    "  - 'I don't mind horror anymore' / 'forget my love of romance' (remove just one saved preference)\n"
    "  - 'quit' to exit"
)


def _stem(w: str) -> str:
    return re.sub(r"(ies|es|s|ing|ed)$", "", w) if len(w) > 4 else w


def overlap_terms(query_tokens: list[str], book: Book, limit: int = 3) -> list[str]:
    words = {_stem(w): w for w in re.findall(r"[a-z]+", book.index_text().lower())}
    out = []
    for t in query_tokens:
        if len(t) <= 2 or t in STOPWORDS:
            continue
        if _stem(t) in words and t not in out:
            out.append(t)
    return out[:limit]


def _facts(b: Book) -> str:
    parts = [b.genre]
    if b.year:
        parts.append(str(b.year))
    if b.pages:
        parts.append(f"{b.pages} pp")
    return ", ".join(parts)


def explain(h: Hit, query_tokens: list[str]) -> list[str]:
    """The reasons shown after 'why:' for one result."""
    why = list(h.reasons)
    terms = overlap_terms(query_tokens, h.book)
    if terms:
        why.insert(0, "mentions " + ", ".join(f"'{t}'" for t in terms))
    if not why:
        why.append("only loosely related to your request" if h.weak else "closest in meaning to your request")
    return why


def format_hits(hits: list[Hit], query_tokens: list[str], start: int = 1) -> str:
    lines = []
    for n, h in enumerate(hits, start=start):
        b = h.book
        flag = "  (weak match)" if h.weak else ""
        lines.append(f"{n}. {b.title} - {b.author} ({_facts(b)})  [match {h.final:.2f}]{flag}")
        lines.append("   why: " + "; ".join(explain(h, query_tokens)))
    return "\n".join(lines)


def results(hits: list[Hit], query_tokens: list[str], preface: str = "", start: int = 1) -> str:
    head = preface + ("\n" if preface else "") + "Here's what I found:\n"
    tail = "\nSay 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020')."
    return head + format_hits(hits, query_tokens, start) + tail


def details(b: Book, remembered: list[str]) -> str:
    avail = f"{b.copies} cop{'y' if b.copies == 1 else 'ies'} on shelf {b.shelf}" if b.copies else "currently no copies"
    txt = (f"{b.title} by {b.author}\n"
           f"Genre: {b.genre}"
           f"{f' | Published: {b.year}' if b.year else ''}{f' | {b.pages} pages' if b.pages else ''} | {avail}\n"
           f"{b.description}")
    if remembered:
        txt += f"\n(Noted your interest in {' and '.join(remembered)} - I'll factor that into future suggestions.)"
    return txt


def profile_summary(p: Profile) -> str:
    if p.is_empty():
        return ("I don't have any saved preferences for you yet. Tell me something like "
                "'I love mysteries' or 'my favourite author is Hamid Rostami'.")
    parts = []
    if p.liked_genres:
        parts.append("genres you like: " + ", ".join(f"{g} ({w})" for g, w in
                                                     sorted(p.liked_genres.items(), key=lambda kv: -kv[1])))
    if p.liked_authors:
        parts.append("authors you like: " + ", ".join(f"{a} ({w})" for a, w in
                                                      sorted(p.liked_authors.items(), key=lambda kv: -kv[1])))
    if p.disliked_genres:
        parts.append("genres to avoid: " + ", ".join(sorted(p.disliked_genres)))
    if p.disliked_authors:
        parts.append("authors to avoid: " + ", ".join(sorted(p.disliked_authors)))
    return "Here's what I remember (weights in brackets):\n  - " + "\n  - ".join(parts)


def clarify_topic(genres: list[str]) -> str:
    return ("Happy to help! To narrow it down, what are you in the mood for? You can describe a theme or plot "
            f"(e.g. 'a heist that goes wrong'), or pick a genre: {', '.join(genres)}.")


def clarify_genre(options: list[str]) -> str:
    numbered = ", ".join(f"({i}) {g}" for i, g in enumerate(options, start=1))
    return (f"That could fit a few different kinds of books: {numbered}. Which would you prefer? "
            "(Reply with a number or genre, or 'any'.)")


def clarify_low_confidence(closest: list[Hit]) -> str:
    near = ", ".join(f"'{h.book.title}' ({h.book.genre})" for h in closest[:2])
    return ("I couldn't find a strong match for that in our catalogue. Could you describe the plot, setting or "
            f"mood a bit more? The closest I have are {near}.")
