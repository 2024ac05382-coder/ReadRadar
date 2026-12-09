"""Conversation memory (L5).

Two distinct mechanisms:
1. SessionState  - short-term working memory for the current conversation: turn history,
                   last query + filters, last results, books already shown, pending
                   clarification question. Lives in RAM for one session.
2. PreferenceStore - long-term user memory in SQLite: liked / disliked genres and authors
                   with weights and provenance (explicit statement vs implicit interest).
                   Persists across sessions and is used to re-rank retrieval results.
"""
from __future__ import annotations

import sqlite3
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from .index import Filters


@dataclass
class SessionState:
    user_id: str
    max_turns: int = 20
    turn: int = 0
    history: deque = field(default_factory=deque)
    last_query: str | None = None
    last_filters: Filters | None = None
    last_results: list[str] = field(default_factory=list)   # book_ids in display order
    shown_ids: set[str] = field(default_factory=set)
    pending: dict | None = None                               # outstanding clarification

    def add_turn(self, role: str, text: str) -> None:
        self.history.append((role, text))
        while len(self.history) > self.max_turns * 2:
            self.history.popleft()

    def snapshot(self) -> dict:
        return {
            "turn": self.turn,
            "last_query": self.last_query,
            "last_filters": self.last_filters.to_dict() if self.last_filters else None,
            "last_results": list(self.last_results),
            "shown": len(self.shown_ids),
            "pending": self.pending,
        }


SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
    user_id    TEXT NOT NULL,
    kind       TEXT NOT NULL CHECK (kind IN ('genre', 'author')),
    value      TEXT NOT NULL,
    polarity   INTEGER NOT NULL CHECK (polarity IN (-1, 1)),
    weight     REAL NOT NULL,
    source     TEXT NOT NULL CHECK (source IN ('explicit', 'implicit')),
    updated_at REAL NOT NULL,
    PRIMARY KEY (user_id, kind, value)
);
"""


@dataclass
class Profile:
    liked_genres: dict[str, float] = field(default_factory=dict)
    liked_authors: dict[str, float] = field(default_factory=dict)
    disliked_genres: set[str] = field(default_factory=set)
    disliked_authors: set[str] = field(default_factory=set)

    def is_empty(self) -> bool:
        return not (self.liked_genres or self.liked_authors or self.disliked_genres or self.disliked_authors)

    def top_genres(self, n: int = 2) -> list[str]:
        return [g for g, _ in sorted(self.liked_genres.items(), key=lambda kv: -kv[1])[:n]]

    def top_authors(self, n: int = 2) -> list[str]:
        return [a for a, _ in sorted(self.liked_authors.items(), key=lambda kv: -kv[1])[:n]]

    def to_dict(self) -> dict:
        return {"liked_genres": self.liked_genres, "liked_authors": self.liked_authors,
                "disliked_genres": sorted(self.disliked_genres), "disliked_authors": sorted(self.disliked_authors)}


class PreferenceStore:
    def __init__(self, db_path: Path):
        db_path = Path(db_path)
        if str(db_path) != ":memory:":
            db_path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: web servers (Gradio) run each event handler on a pool thread, so the
        # connection created when a session starts is later used from other threads.
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.execute(SCHEMA)
        self.conn.commit()

    def set_explicit(self, user_id: str, kind: str, value: str, polarity: int, weight: float) -> None:
        """An explicit statement always wins: it overwrites polarity and resets weight."""
        self.conn.execute(
            "INSERT INTO preferences VALUES (?,?,?,?,?, 'explicit', ?) "
            "ON CONFLICT(user_id, kind, value) DO UPDATE SET polarity=excluded.polarity, "
            "weight=excluded.weight, source='explicit', updated_at=excluded.updated_at",
            (user_id, kind, value, polarity, weight, time.time()))
        self.conn.commit()

    def add_implicit(self, user_id: str, kind: str, value: str, weight: float) -> bool:
        """Implicit interest (e.g. opening details) adds weight but never overrides an explicit dislike.
        Returns True if stored."""
        row = self.conn.execute("SELECT polarity FROM preferences WHERE user_id=? AND kind=? AND value=?",
                                (user_id, kind, value)).fetchone()
        if row and row[0] < 0:
            return False
        self.conn.execute(
            "INSERT INTO preferences VALUES (?,?,?,1,?, 'implicit', ?) "
            "ON CONFLICT(user_id, kind, value) DO UPDATE SET weight=preferences.weight + excluded.weight, "
            "updated_at=excluded.updated_at",
            (user_id, kind, value, weight, time.time()))
        self.conn.commit()
        return True

    def profile(self, user_id: str) -> Profile:
        p = Profile()
        for kind, value, polarity, weight in self.conn.execute(
                "SELECT kind, value, polarity, weight FROM preferences WHERE user_id=?", (user_id,)):
            if polarity > 0:
                (p.liked_genres if kind == "genre" else p.liked_authors)[value] = round(weight, 2)
            else:
                (p.disliked_genres if kind == "genre" else p.disliked_authors).add(value)
        return p

    def remove(self, user_id: str, kind: str, value: str) -> bool:
        """Delete one stored preference (like or dislike). Returns True if something was removed."""
        cur = self.conn.execute("DELETE FROM preferences WHERE user_id=? AND kind=? AND value=?",
                                (user_id, kind, value))
        self.conn.commit()
        return cur.rowcount > 0

    def forget(self, user_id: str) -> int:
        cur = self.conn.execute("DELETE FROM preferences WHERE user_id=?", (user_id,))
        self.conn.commit()
        return cur.rowcount
