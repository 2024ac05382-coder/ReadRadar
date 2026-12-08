"""Measures semantic retrieval quality (L6) on a labelled query set: Hit@1, Hit@3, MRR@5.

Usage: python scripts/eval_retrieval.py [--encoder auto|minilm|spacy] [--out evidence/retrieval_eval.md]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.catalogue import Catalogue  # noqa: E402
from bookfinder.config import Settings  # noqa: E402
from bookfinder.embedder import load_encoder  # noqa: E402
from bookfinder.index import BookIndex  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default=None)
    ap.add_argument("--queries", type=Path, default=ROOT / "eval" / "retrieval_queries.csv")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    s = Settings()
    enc = load_encoder(args.encoder or s.encoder, s.model_name)
    cat = Catalogue.from_csv(ROOT / "tests" / "fixtures" / "books.csv")
    idx = BookIndex(cat, enc, s.index_dir)
    idx.load_or_build()

    rows = list(csv.DictReader(open(args.queries, encoding="utf-8")))
    lines = [f"# Retrieval evaluation ({enc.name}, {len(rows)} labelled queries, {len(cat)} books)", "",
             "| # | Type | Query | Expected | Top-3 returned (score) | Rank |", "|---|---|---|---|---|---|"]
    h1 = h3 = 0
    rr, lat = [], []
    by_type: dict[str, list[int]] = {}
    for n, r in enumerate(rows, 1):
        rel = set(r["relevant_ids"].split(";"))
        t0 = time.perf_counter()
        hits = idx.search(r["query"], k=5)
        lat.append((time.perf_counter() - t0) * 1000)
        ids = [h.book.book_id for h in hits]
        rank = next((i + 1 for i, b in enumerate(ids) if b in rel), None)
        h1 += rank == 1
        h3 += bool(rank and rank <= 3)
        rr.append(1 / rank if rank else 0.0)
        by_type.setdefault(r.get("type", "all"), []).append(int(bool(rank and rank <= 3)))
        top3 = ", ".join(f"{h.book.book_id} ({h.score:.2f})" for h in hits[:3])
        lines.append(f"| {n} | {r.get('type', '')} | {r['query']} | {r['relevant_ids']} | {top3} | {rank or '>5'} |")
    k = len(rows)
    summary = (f"Hit@1 = {h1 / k:.2f} ({h1}/{k}) | Hit@3 = {h3 / k:.2f} ({h3}/{k}) | "
               f"MRR@5 = {sum(rr) / k:.2f} | median query latency = {statistics.median(lat):.1f} ms")
    per_type = " | ".join(f"Hit@3[{t}] = {sum(v) / len(v):.2f} ({sum(v)}/{len(v)})" for t, v in by_type.items())
    summary += "\n" + per_type
    lines += ["", "**" + summary.replace("\n", "**  \n**") + "**", ""]
    print(summary)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(lines), encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
