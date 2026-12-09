"""Tests for MMR result diversification (L6): the pure function, the settings, and the agent behaviour."""
from __future__ import annotations

import numpy as np
import pytest

from bookfinder.config import Settings
from bookfinder.dialogue import BookFinderAgent
from bookfinder.index import BookIndex, Hit, mmr_select
from bookfinder.memory import PreferenceStore


def _hits(catalogue, ids_scores):
    return [Hit(catalogue.by_id[i], s) for i, s in ids_scores]


# Three near-duplicate vectors (A1, A2, A3) and one clearly different one (B). Rows are not normalised on purpose.
VECS = np.array([[0.90, 0.436, 0.0, 0.0],      # A1
                 [0.88, 0.475, 0.0, 0.0],      # A2: nearly the same as A1
                 [0.86, 0.510, 0.0, 0.0],      # A3: nearly the same as A1
                 [0.60, -0.20, 0.775, 0.0]])   # B: different direction
IDS = [("B013", 0.90), ("B015", 0.88), ("B011", 0.86), ("B025", 0.60)]


def ids(hits):
    return [h.book.book_id for h in hits]


# ---------------------------------------------------------------- mmr_select
def test_lambda_one_keeps_the_relevance_order(catalogue):
    hits = _hits(catalogue, IDS)
    assert ids(mmr_select(hits, VECS, k=3, lam=1.0)) == ["B013", "B015", "B011", "B025"]


def test_a_different_book_is_promoted_over_near_duplicates(catalogue):
    out = mmr_select(_hits(catalogue, IDS), VECS, k=3, lam=0.5)
    assert ids(out)[:3] == ["B013", "B025", "B015"]            # B (different) now second, A3 pushed out of the top 3
    assert ids(out)[3] == "B011"                                # the rest keep their relative order


def test_first_pick_is_always_the_most_relevant(catalogue):
    for lam in (0.0, 0.3, 0.7, 1.0):
        assert ids(mmr_select(_hits(catalogue, IDS), VECS, k=3, lam=lam))[0] == "B013"


def test_result_is_a_permutation_of_the_input(catalogue):
    out = mmr_select(_hits(catalogue, IDS), VECS, k=2, lam=0.4)
    assert sorted(ids(out)) == sorted(i for i, _ in IDS)


def test_k_larger_than_the_pool_and_empty_input_do_not_crash(catalogue):
    hits = _hits(catalogue, IDS)
    assert sorted(ids(mmr_select(hits, VECS, k=50, lam=0.5))) == sorted(ids(hits))
    assert mmr_select([], np.zeros((0, 4)), k=3) == []
    assert ids(mmr_select(hits, VECS, k=0)) == ids(hits)


def test_deterministic_and_does_not_modify_the_input(catalogue):
    hits = _hits(catalogue, IDS)
    first = ids(mmr_select(hits, VECS, k=3, lam=0.5))
    assert ids(hits) == [i for i, _ in IDS]
    assert ids(mmr_select(hits, VECS, k=3, lam=0.5)) == first


def test_identical_candidates_fall_back_to_original_order(catalogue):
    same = np.ones((3, 4))
    assert ids(mmr_select(_hits(catalogue, IDS[:3]), same, k=3, lam=0.5)) == ["B013", "B015", "B011"]


def test_wrong_number_of_vectors_is_rejected(catalogue):
    with pytest.raises(ValueError):
        mmr_select(_hits(catalogue, IDS), VECS[:2], k=3)


def test_lambda_is_clamped_to_the_valid_range(catalogue):
    hits = _hits(catalogue, IDS)
    assert ids(mmr_select(hits, VECS, k=3, lam=7.0)) == ids(mmr_select(hits, VECS, k=3, lam=1.0))
    assert ids(mmr_select(hits, VECS, k=3, lam=-3.0)) == ids(mmr_select(hits, VECS, k=3, lam=0.0))


# ---------------------------------------------------------------- settings
def test_diversification_is_off_by_default(monkeypatch):
    monkeypatch.delenv("BF_DIVERSIFY", raising=False)
    assert Settings().diversify is False


@pytest.mark.parametrize("value,expected", [("1", True), ("true", True), ("ON", True), ("0", False), ("no", False)])
def test_diversify_environment_switch(monkeypatch, value, expected):
    monkeypatch.setenv("BF_DIVERSIFY", value)
    assert Settings().diversify is expected


def test_lambda_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("BF_MMR_LAMBDA", "0.4")
    assert Settings().mmr_lambda == pytest.approx(0.4)


# ---------------------------------------------------------------- agent behaviour
class StubEncoder:
    """A1-A3 and B get the VECS directions; every other catalogue book points away from the query (see _agent)."""
    name = "stub"
    model_name = "stub"
    low_confidence = 0.0
    ambiguity_spread = 0.0

    def __init__(self, catalogue):
        self.by_text = {catalogue.by_id[i].index_text(): VECS[n] for n, (i, _) in enumerate(IDS)}

    def is_low_confidence(self, query, top_score):
        return top_score < self.low_confidence

    def fit(self, corpus):
        return None

    def state(self):
        return {}

    def load_state(self, state):
        return None

    def encode(self, texts):
        query = np.array([1.0, 0, 0, 0])
        out = np.asarray([self.by_text.get(t, query) for t in texts], dtype="float32")   # unknown text = the query
        return out / np.linalg.norm(out, axis=1, keepdims=True)


def _agent(catalogue, tmp_path, diversify, lam=0.5):
    enc = StubEncoder(catalogue)
    # every catalogue text that is not one of the four documents must not look like the query
    texts = [b.index_text() for b in catalogue.books]
    enc.by_text.update({t: np.array([0, 0, 0, 1.0]) for t in texts if t not in enc.by_text})
    idx = BookIndex(catalogue, enc, tmp_path / "idx")
    idx.build()
    s = Settings()
    s.diversify, s.mmr_lambda = diversify, lam
    return BookFinderAgent(s, catalogue, idx, PreferenceStore(tmp_path / "m.sqlite"), "u", log_path=None)


def test_agent_order_is_unchanged_when_diversification_is_off(catalogue, tmp_path):
    r = _agent(catalogue, tmp_path, diversify=False).handle("gripping tales unfold")
    assert r.data["results"] == ["B013", "B015", "B011"]


def test_agent_promotes_a_different_book_when_diversification_is_on(catalogue, tmp_path):
    # B001 etc. have relevance 0 and are unlike everything picked; without the relevance floor plain MMR
    # would promote one of them into the top 3 ahead of the strong near-duplicate B015.
    a = _agent(catalogue, tmp_path, diversify=True)
    r = a.handle("gripping tales unfold")
    assert r.data["results"] == ["B013", "B025", "B015"]
    assert "adds variety to the list" in r.text
    assert a.last_trace["diversified"]["after"][:3] == ["B013", "B025", "B015"]


def test_agent_with_lambda_one_matches_the_plain_order(catalogue, tmp_path):
    r = _agent(catalogue, tmp_path, diversify=True, lam=1.0).handle("gripping tales unfold")
    assert r.data["results"] == ["B013", "B015", "B011"]


def test_relevance_floor_is_what_keeps_filler_out(catalogue, tmp_path):
    """Documents the failure mode the floor prevents: with the floor disabled, a zero-relevance book that is merely
    unlike the picks displaces the strong near-duplicate."""
    a = _agent(catalogue, tmp_path, diversify=True)
    a.s.mmr_min_ratio = 0.0
    r = a.handle("gripping tales unfold")
    assert "B015" not in r.data["results"]
    assert all(i not in ("B013", "B015", "B011", "B025") for i in r.data["results"][2:])

