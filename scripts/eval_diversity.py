"""Measures what MMR diversification (L6) does to the top-3 list, with and without it.

For the 32 labelled retrieval queries plus some broad queries, the full dialogue agent answers twice: with
`diversify` off (plain relevance order) and on. Only answers that show a result list in BOTH modes are compared.
Reported per mode: Hit@3 on the labelled queries (does MMR cost relevance?), distinct authors and genres in the
top 3 and mean pairwise similarity of the top 3 (does it add variety?), and in how many queries the list changed.

Usage: python scripts/eval_diversity.py [--encoder auto|minilm|spacy] [--lambda 0.7] [--out evidence/diversity_eval.md]
The numbers depend on the encoder and on a 60-book catalogue; report them as measured, whatever they show.
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import statistics
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.catalogue import Catalogue  # noqa: E402
from bookfinder.config import Settings  # noqa: E402
from bookfinder.dialogue import BookFinderAgent  # noqa: E402
from bookfinder.embedder import load_encoder  # noqa: E402
from bookfinder.index import BookIndex  # noqa: E402
from bookfinder.memory import PreferenceStore  # noqa: E402

BROAD_QUERIES = [
    "a book about friendship", "a story about a journey", "something with a mystery", "a book about science",
    "a story of survival", "a book about family", "something exciting to read", "a story set in a small village",
    "a book about the future", "a story about love and loss",
]


def pairwise_similarity(encoder, texts: list[str]) -> float:
    """Mean cosine similarity over all pairs of the given texts (0 for fewer than two)."""
    if len(texts) < 2:
        return 0.0
    v = np.asarray(encoder.encode(texts), dtype="float32")
    v = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    sim = v @ v.T
    iu = np.triu_indices(len(texts), k=1)
    return float(sim[iu].mean())


def top3(agent: BookFinderAgent, query: str) -> list[str] | None:
    agent.new_session()
    reply = agent.handle(query)
    hits = reply.data.get("hits")
    return [h["book_id"] for h in hits] if hits else None


def summarise(lists: dict[str, list[str]], labelled: dict[str, set[str]], catalogue, encoder) -> dict:
    authors = [len({catalogue.by_id[i].author for i in ids}) for ids in lists.values()]
    genres = [len({catalogue.by_id[i].genre for i in ids}) for ids in lists.values()]
    sims = [pairwise_similarity(encoder, [catalogue.by_id[i].index_text() for i in ids]) for ids in lists.values()]
    hit = [bool(labelled[q] & set(ids)) for q, ids in lists.items() if q in labelled]
    return {"authors": statistics.mean(authors), "genres": statistics.mean(genres), "sim": statistics.mean(sims),
            "hit3": (sum(hit) / len(hit)) if hit else float("nan"), "n_hit": len(hit)}


def render(enc_name: str, s: Settings, n_books: int, base: dict, div: dict, n: int, changed: int, skipped: int) -> str:
    L = [f"# Diversification evaluation ({enc_name}, {n_books} books)", "",
         f"MMR settings: lambda = {s.mmr_lambda}, pool = {s.mmr_pool}, relevance floor = {s.mmr_min_ratio} x best score, "
         f"top_k = {s.top_k}. {n} queries answered with a result list in both modes ({skipped} skipped because at least one "
         f"mode asked a clarifying question instead of listing books).", "",
         "| Mode | Hit@3 (labelled queries) | Distinct authors in top 3 | Distinct genres in top 3 | Mean pairwise similarity |",
         "|---|---|---|---|---|"]
    for name, m in (("relevance only (MMR off)", base), ("MMR on", div)):
        L.append(f"| {name} | {m['hit3']:.2f} ({m['n_hit']} labelled queries) | {m['authors']:.2f} | {m['genres']:.2f} | "
                 f"{m['sim']:.3f} |")
    L += ["", f"**The top-3 list changed in {changed} of {n} queries.** Lower pairwise similarity and more distinct authors "
              "mean more variety; Hit@3 shows what that costs in relevance.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default=None)
    ap.add_argument("--lambda", dest="lam", type=float, default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    s = Settings()
    if args.lam is not None:
        s.mmr_lambda = args.lam
    enc = load_encoder(args.encoder or s.encoder, s.model_name)
    cat = Catalogue.from_csv(ROOT / "tests" / "fixtures" / "books.csv")
    rows = list(csv.DictReader(open(ROOT / "eval" / "retrieval_queries.csv", encoding="utf-8")))
    labelled = {r["query"]: set(r["relevant_ids"].split(";")) for r in rows}
    queries = list(labelled) + BROAD_QUERIES
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        index = BookIndex(cat, enc, tmp / "index")
        index.load_or_build()
        store = PreferenceStore(tmp / "mem.sqlite")
        off = BookFinderAgent(dataclasses.replace(s, diversify=False), cat, index, store, "div-off", log_path=None)
        on = BookFinderAgent(dataclasses.replace(s, diversify=True), cat, index, store, "div-on", log_path=None)
        plain, mmr = {}, {}
        for q in queries:
            a, b = top3(off, q), top3(on, q)
            if a is not None and b is not None:
                plain[q], mmr[q] = a, b
        store.conn.close()
        skipped = len(queries) - len(plain)
        changed = sum(plain[q] != mmr[q] for q in plain)
        text = render(enc.name, s, len(cat), summarise(plain, labelled, cat, enc), summarise(mmr, labelled, cat, enc),
                      len(plain), changed, skipped)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
