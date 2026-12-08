"""Shared fixtures. The real encoder (MiniLM, or the offline fallback) is loaded once per test run.
Set BF_ENCODER=minilm|spacy|auto to choose; default 'auto'."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.catalogue import Catalogue  # noqa: E402
from bookfinder.config import Settings  # noqa: E402
from bookfinder.dialogue import BookFinderAgent  # noqa: E402
from bookfinder.embedder import load_encoder  # noqa: E402
from bookfinder.index import BookIndex  # noqa: E402
from bookfinder.memory import PreferenceStore  # noqa: E402


@pytest.fixture(scope="session")
def catalogue():
    return Catalogue.from_csv(ROOT / "tests" / "fixtures" / "books.csv")


@pytest.fixture(scope="session")
def real_index(catalogue, tmp_path_factory):
    s = Settings()
    enc = load_encoder(os.getenv("BF_ENCODER", "auto"), s.model_name)
    idx = BookIndex(catalogue, enc, tmp_path_factory.mktemp("index"))
    idx.build()
    return idx


@pytest.fixture
def make_agent(catalogue, real_index, tmp_path):
    """make_agent(user='u', index=None, db=None) -> agent with an isolated SQLite memory file."""
    def _make(user: str = "tester", index=None, db: Path | None = None):
        s = Settings()
        store = PreferenceStore(db or tmp_path / "memory.sqlite")
        return BookFinderAgent(s, catalogue, index or real_index, store, user, log_path=tmp_path / "log.jsonl")
    return _make


class FakeEncoder:
    """Deterministic encoder for dialogue-logic tests: each query maps to a fixed vector chosen
    so that the scores against the catalogue are known in advance."""
    name = "fake"
    low_confidence = 0.25
    ambiguity_spread = 0.06

    def __init__(self, catalogue: Catalogue, query_scores: dict[str, dict[str, float]]):
        self.ids = [b.book_id for b in catalogue.books]
        self.dim = len(self.ids)
        self.query_scores = query_scores
        self._doc_mode = True

    def is_low_confidence(self, query, top_score):
        return top_score < self.low_confidence

    def fit(self, corpus):
        return None

    def state(self):
        return {}

    def load_state(self, state):
        return None

    def encode(self, texts):
        if len(texts) == len(self.ids):      # catalogue: one-hot vector per book
            return np.eye(self.dim, dtype="float32")
        out = np.zeros((len(texts), self.dim), dtype="float32")
        for r, t in enumerate(texts):         # query: score per book id
            for key, scores in self.query_scores.items():
                if key in t:
                    for bid, sc in scores.items():
                        out[r, self.ids.index(bid)] = sc
        return out


@pytest.fixture
def fake_index(catalogue, tmp_path):
    def _make(query_scores):
        idx = BookIndex(catalogue, FakeEncoder(catalogue, query_scores), tmp_path / "fake_index")
        idx.build()
        return idx
    return _make
