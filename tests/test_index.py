"""Tests for BookIndex persistence and staleness detection (L6)."""
from __future__ import annotations

import numpy as np

from bookfinder.index import BookIndex


class StubEncoder:
    """Deterministic encoder. Two stubs share `name` (like every MiniLM-family model) but differ in model_name."""
    name = "stub"
    low_confidence = 0.0
    ambiguity_spread = 0.05

    def __init__(self, model_name: str, seed: int):
        self.model_name = model_name
        self.seed = seed

    def fit(self, corpus):
        return None

    def state(self):
        return {}

    def load_state(self, state):
        return None

    def encode(self, texts):
        rng = np.random.default_rng(self.seed)
        v = rng.normal(size=(len(texts), 8)).astype("float32")
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_index_is_reloaded_when_nothing_changed(catalogue, tmp_path):
    first = BookIndex(catalogue, StubEncoder("model-a", 1), tmp_path)
    assert first.load_or_build() == "built"
    second = BookIndex(catalogue, StubEncoder("model-a", 1), tmp_path)
    assert second.load_or_build() == "loaded"


def test_index_is_rebuilt_when_the_embedding_model_changes(catalogue, tmp_path):
    """A different model with the same encoder name (and, e.g., the same 384 dimensions) must not
    silently reuse vectors that another model produced."""
    BookIndex(catalogue, StubEncoder("model-a", 1), tmp_path).load_or_build()
    other = BookIndex(catalogue, StubEncoder("model-b", 2), tmp_path)
    assert other.load_or_build() == "built"
    expected = StubEncoder("model-b", 2).encode([b.index_text() for b in catalogue.books])
    assert np.allclose(other.index.reconstruct(0), expected[0])
