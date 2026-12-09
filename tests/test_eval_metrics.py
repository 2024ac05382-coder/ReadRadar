"""The retrieval-experiment script reports Hit@k and MRR; check its arithmetic on a hand-made score matrix."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_encoders.py"


@pytest.fixture(scope="module")
def compare():
    spec = importlib.util.spec_from_file_location("compare_encoders", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rank_metrics_on_known_scores(compare):
    ids = ["A", "B", "C", "D", "E", "F"]
    scores = np.array([
        [0.9, 0.1, 0.2, 0.0, 0.0, 0.0],      # relevant A -> rank 1
        [0.1, 0.5, 0.9, 0.0, 0.0, 0.0],      # relevant B -> rank 2 (C is first)
        [0.9, 0.8, 0.7, 0.6, 0.5, 0.1],      # relevant D -> rank 4: outside top 3, inside top 5
        [0.9, 0.8, 0.7, 0.6, 0.5, 0.1],      # relevant F -> rank 6: not in the top 5 at all
    ])
    rel = [{"A"}, {"B"}, {"D"}, {"F"}]
    m = compare.rank_metrics(scores, ids, rel, ["x", "x", "y", "y"])
    assert m["hit1"] == pytest.approx(1 / 4)
    assert m["hit3"] == pytest.approx(2 / 4)
    assert m["mrr"] == pytest.approx((1 + 0.5 + 0.25 + 0) / 4)
    assert m["by_type"] == {"x": 1.0, "y": 0.0}


def test_any_of_several_relevant_books_counts(compare):
    scores = np.array([[0.2, 0.9, 0.8, 0.1]])
    m = compare.rank_metrics(scores, ["A", "B", "C", "D"], [{"C", "D"}], ["x"])
    assert m["hit1"] == 0 and m["hit3"] == 1 and m["mrr"] == pytest.approx(0.5)   # C is ranked 2nd


def test_render_names_the_best_variant(compare):
    results = [
        {"model": "MiniLM", "text": "title+genre+description (current)", "dim": 384, "latency_ms": 5.0,
         "hit1": 0.5, "hit3": 0.75, "mrr": 0.6, "by_type": {"overlap": 0.9, "paraphrase": 0.4}},
        {"model": "BGE", "text": "description only", "dim": 384, "latency_ms": 6.0,
         "hit1": 0.6, "hit3": 0.8, "mrr": 0.7, "by_type": {"overlap": 0.9, "paraphrase": 0.5}},
    ]
    text = compare.render(results, 60, 32)
    assert "Best by Hit@3 then MRR: BGE with 'description only'" in text
    assert "Hit@3 [paraphrase]" in text
