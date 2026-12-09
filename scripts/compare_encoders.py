"""Retrieval experiments for L6: which embedding model and which indexed text work best on this catalogue?

Experiment 1 - embedding model: MiniLM-L6 (current default), BGE-small and E5-small.
Experiment 2 - indexed text: description only / title+genre+description (current) / title+author+genre+description.
Every (model, text) pair is scored on the labelled queries in eval/retrieval_queries.csv with Hit@1, Hit@3 and
MRR@5, using exact cosine search (identical to FAISS IndexFlatIP on normalised vectors).

Models are downloaded from Hugging Face on first use (needs internet and `pip install sentence-transformers`).
BGE and E5 need a query/passage prefix; the prefixes below follow each model card. The result is a measurement on
a 60-book catalogue and 32 queries: report it as such, and keep MiniLM as the default unless a variant is clearly better.

Usage: python scripts/compare_encoders.py [--models MiniLM,BGE,E5] [--out evidence/encoder_comparison.md]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.catalogue import Catalogue  # noqa: E402

# short name -> (Hugging Face model id, query prefix, passage prefix)
MODELS = {
    "MiniLM": ("sentence-transformers/all-MiniLM-L6-v2", "", ""),
    "BGE": ("BAAI/bge-small-en-v1.5", "Represent this sentence for searching relevant passages: ", ""),
    "E5": ("intfloat/e5-small-v2", "query: ", "passage: "),
}

TEXT_VARIANTS = {
    "description only": lambda b: b.description,
    "title+genre+description (current)": lambda b: b.index_text(),
    "title+author+genre+description": lambda b: f"{b.title}. {b.author}. {b.genre}. {b.description}",
}


def rank_metrics(scores: np.ndarray, book_ids: list[str], relevant: list[set[str]], kinds: list[str]) -> dict:
    """scores: (queries, books) cosine matrix. Returns Hit@1, Hit@3, MRR@5 overall and Hit@3 per query type."""
    h1 = h3 = 0
    rr = []
    by_type: dict[str, list[int]] = {}
    for qi, rel in enumerate(relevant):
        order = np.argsort(-scores[qi], kind="stable")[:5]
        ranked = [book_ids[j] for j in order]
        rank = next((i + 1 for i, b in enumerate(ranked) if b in rel), None)
        h1 += rank == 1
        hit3 = bool(rank and rank <= 3)
        h3 += hit3
        rr.append(1 / rank if rank else 0.0)
        by_type.setdefault(kinds[qi], []).append(int(hit3))
    n = len(relevant)
    return {"hit1": h1 / n, "hit3": h3 / n, "mrr": sum(rr) / n,
            "by_type": {t: sum(v) / len(v) for t, v in by_type.items()}}


class SentenceTransformerEncoder:
    def __init__(self, model_id: str, query_prefix: str, passage_prefix: str):
        from sentence_transformers import SentenceTransformer   # heavy import, only when actually used
        self.model = SentenceTransformer(model_id)
        self.qp, self.pp = query_prefix, passage_prefix
        self.dim = self.model.get_sentence_embedding_dimension()

    def docs(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode([self.pp + t for t in texts], normalize_embeddings=True,
                                            show_progress_bar=False), dtype="float32")

    def queries(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode([self.qp + t for t in texts], normalize_embeddings=True,
                                            show_progress_bar=False), dtype="float32")


def run(encoders: dict, catalogue: Catalogue, rows: list[dict]) -> list[dict]:
    ids = [b.book_id for b in catalogue.books]
    relevant = [set(r["relevant_ids"].split(";")) for r in rows]
    kinds = [r.get("type", "all") for r in rows]
    queries = [r["query"] for r in rows]
    results = []
    for name, enc in encoders.items():
        qv = enc.queries(queries)
        # query latency: encode one query at a time, as the app does
        lat = []
        for q in queries[:10]:
            t0 = time.perf_counter()
            enc.queries([q])
            lat.append((time.perf_counter() - t0) * 1000)
        for variant, make_text in TEXT_VARIANTS.items():
            dv = enc.docs([make_text(b) for b in catalogue.books])
            m = rank_metrics(qv @ dv.T, ids, relevant, kinds)
            results.append({"model": name, "text": variant, "dim": getattr(enc, "dim", dv.shape[1]),
                            "latency_ms": statistics.median(lat), **m})
    return results


def render(results: list[dict], n_books: int, n_queries: int) -> str:
    kinds = sorted({t for r in results for t in r["by_type"]})
    head = "| Model | Indexed text | Dim | Hit@1 | Hit@3 | MRR@5 | " + " | ".join(f"Hit@3 [{k}]" for k in kinds) + \
           " | Median query encode (ms) |"
    L = [f"# Encoder and indexed-text comparison ({n_books} books, {n_queries} labelled queries)", "",
         "Exact cosine search over normalised vectors (equivalent to FAISS `IndexFlatIP`). Same queries as "
         "`evidence/retrieval_eval.md`.", "", head, "|" + "---|" * (7 + len(kinds))]
    for r in results:
        per = " | ".join(f"{r['by_type'].get(k, float('nan')):.2f}" for k in kinds)
        L.append(f"| {r['model']} | {r['text']} | {r['dim']} | {r['hit1']:.2f} | {r['hit3']:.2f} | {r['mrr']:.2f} | "
                 f"{per} | {r['latency_ms']:.1f} |")
    best = max(results, key=lambda r: (r["hit3"], r["mrr"], r["hit1"]))
    cur = next(r for r in results if r["model"] == "MiniLM" and r["text"].endswith("(current)"))
    L += ["", f"**Best by Hit@3 then MRR: {best['model']} with '{best['text']}' (Hit@3 {best['hit3']:.2f}, "
              f"MRR {best['mrr']:.2f}). Current default (MiniLM, current text): Hit@3 {cur['hit3']:.2f}, "
              f"MRR {cur['mrr']:.2f}.**", "",
          "With only 32 queries one query changes Hit@3 by 0.03, so treat small differences as noise.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS), help="comma-separated subset of: " + ", ".join(MODELS))
    ap.add_argument("--queries", type=Path, default=ROOT / "eval" / "retrieval_queries.csv")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    cat = Catalogue.from_csv(ROOT / "tests" / "fixtures" / "books.csv")
    rows = list(csv.DictReader(open(args.queries, encoding="utf-8")))
    encoders = {}
    for name in args.models.split(","):
        name = name.strip()
        if name not in MODELS:
            print(f"unknown model {name!r}; choose from {', '.join(MODELS)}", file=sys.stderr)
            return 2
        encoders[name] = SentenceTransformerEncoder(*MODELS[name])
    text = render(run(encoders, cat, rows), len(cat), len(rows))
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
