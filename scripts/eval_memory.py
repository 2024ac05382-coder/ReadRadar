"""Measures the memory capability (L5) on the offline fixture catalogue.

Experiment A - personalisation lift: for every genre G, store "I like G" and compare the top-3 results for a set
of cross-genre probe queries with and without that profile (share of top-3 slots filled by G; whether the
originally best book is still in the top 3, i.e. relevance is not destroyed).
Experiment B - dislike compliance: for every genre D, store "I don't like D" and run the full dialogue agent on
the probe queries plus the labelled retrieval queries; count answers that still contain D. Queries that name D
themselves are skipped because the current request is allowed to override a stored dislike (see T06/T06b).

Usage: python scripts/eval_memory.py [--encoder auto|minilm|spacy] [--out evidence/memory_eval.md]
Numbers depend on the encoder; the header of the output file states which one produced them.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.catalogue import Catalogue  # noqa: E402
from bookfinder.config import Settings  # noqa: E402
from bookfinder.dialogue import BookFinderAgent  # noqa: E402
from bookfinder.embedder import load_encoder  # noqa: E402
from bookfinder.index import BookIndex  # noqa: E402
from bookfinder.memory import PreferenceStore  # noqa: E402

# Deliberately generic: each could plausibly be answered by several genres, which is where memory should matter.
PROBE_QUERIES = [
    "a story set in winter",
    "a family secret that comes to light",
    "a journey across the sea",
    "friendship and loss",
    "a young person discovering a hidden talent",
    "an old house with a history",
    "a war and its aftermath",
    "a woman who starts a new life",
    "a mysterious disappearance",
    "someone fighting against the odds",
]
POOL = 10          # candidates considered before taking the top 3
TOP = 3


def personalisation_lift(agent: BookFinderAgent, index: BookIndex, store: PreferenceStore, genres: list[str]):
    """Returns (rows, overall) for experiment A."""
    rows = []
    for g in genres:
        user = f"like-{g}"
        store.set_explicit(user, "genre", g, 1, agent.s.explicit_weight)
        prof = store.profile(user)
        base_share, pers_share, kept = [], [], []
        for q in PROBE_QUERIES:
            base = index.search(q, k=POOL)
            pers = agent._personalise(index.search(q, k=POOL), prof)
            b3, p3 = base[:TOP], pers[:TOP]
            base_share.append(sum(h.book.genre == g for h in b3) / TOP)
            pers_share.append(sum(h.book.genre == g for h in p3) / TOP)
            kept.append(b3[0].book.book_id in {h.book.book_id for h in p3})
        rows.append((g, statistics.mean(base_share), statistics.mean(pers_share), sum(kept), len(kept)))
    overall = (statistics.mean(r[1] for r in rows), statistics.mean(r[2] for r in rows),
               sum(r[3] for r in rows), sum(r[4] for r in rows))
    return rows, overall


def dislike_compliance(make_agent, store: PreferenceStore, genres: list[str], queries: list[str]):
    """Returns (rows, totals) for experiment B. Each row: genre, answered, clarified, skipped, violations."""
    rows = []
    for d in genres:
        user = f"dislike-{d}"
        store.set_explicit(user, "genre", d, -1, 2.0)
        answered = clarified = skipped = violations = 0
        for q in queries:
            agent = make_agent(user)
            if d in agent.nlu.parse(q).slots.genres:      # the request itself names the genre: override is intended
                skipped += 1
                continue
            reply = agent.handle(q)
            results = reply.data.get("results")
            if results:
                answered += 1
                violations += sum(agent.catalogue.by_id[i].genre == d for i in results)
            else:
                clarified += 1
        rows.append((d, answered, clarified, skipped, violations))
    totals = tuple(sum(r[i] for r in rows) for i in (1, 2, 3, 4))
    return rows, totals


def render(enc_name: str, n_books: int, a_rows, a_all, b_rows, b_tot, n_queries: int) -> str:
    L = [f"# Memory evaluation ({enc_name}, {n_books} books, {len(PROBE_QUERIES)} probe queries)", "",
         "## A. Personalisation lift (stored 'I like G' vs no profile)", "",
         "| Liked genre | Share of top-3 from genre, no profile | Share with profile | Best original hit still in top-3 |",
         "|---|---|---|---|"]
    for g, b, p, k, n in a_rows:
        L.append(f"| {g} | {b:.2f} | {p:.2f} | {k}/{n} |")
    L += ["", f"**Mean share of top-3 from the liked genre: {a_all[0]:.2f} without profile -> {a_all[1]:.2f} with profile; "
              f"original best hit kept in top-3 in {a_all[2]}/{a_all[3]} cases.**", "",
          "## B. Dislike compliance (stored 'I don't like D', full dialogue agent)", "",
          f"Queries per genre: {n_queries} (probe + labelled retrieval queries). Queries naming the genre are skipped.", "",
          "| Disliked genre | Answered | Clarifying question | Skipped (names genre) | Disliked-genre books shown |",
          "|---|---|---|---|---|"]
    for d, a, c, s, v in b_rows:
        L.append(f"| {d} | {a} | {c} | {s} | {v} |")
    L += ["", f"**Total: {b_tot[0]} answers, {b_tot[1]} clarifying questions, {b_tot[2]} skipped; "
              f"disliked-genre books shown = {b_tot[3]}.**", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    s = Settings()
    enc = load_encoder(args.encoder or s.encoder, s.model_name)
    cat = Catalogue.from_csv(ROOT / "tests" / "fixtures" / "books.csv")
    labelled = [r["query"] for r in csv.DictReader(open(ROOT / "eval" / "retrieval_queries.csv", encoding="utf-8"))]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        index = BookIndex(cat, enc, tmp / "index")
        index.load_or_build()
        store = PreferenceStore(tmp / "mem.sqlite")

        def make_agent(user: str) -> BookFinderAgent:
            return BookFinderAgent(s, cat, index, store, user, log_path=tmp / "log.jsonl")

        genres = sorted(cat.genres)
        agent = make_agent("probe")
        a_rows, a_all = personalisation_lift(agent, index, store, genres)
        queries = PROBE_QUERIES + labelled
        b_rows, b_tot = dislike_compliance(make_agent, store, genres, queries)
        store.conn.close()                    # release the SQLite file so the temp dir can be removed on Windows
    text = render(enc.name, len(cat), a_rows, a_all, b_rows, b_tot, len(queries))
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
