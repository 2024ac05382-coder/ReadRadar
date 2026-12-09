# Cross-module review: `src/bookfinder/index.py` (L6 semantic retrieval)

Reviewer: Anandhalakshmi PA (2025aa05683), memory/tests area.
Code owner: Hareesh Kumar (2024ac05382), retrieval area.
Reviewed at commit `875b30e` (before the fix described in finding 1).

Scope: `Filters`, `Hit`, `BookIndex.build`, `load_or_build` and `search`, and how `dialogue.py` and
`memory.py` use them.

## What works well
- **Cosine search is correct by construction.** `embedder.py` returns L2-normalised vectors, so the exact
  `IndexFlatIP` inner product equals cosine similarity (`embedder.py` lines 8 and 26-29).
- **Stale and corrupt indexes are handled.** `load_or_build` rebuilds when the catalogue fingerprint changes
  or when the files cannot be read (test N04).
- **Failures are contained.** Search errors are wrapped in `RetrievalError` with the original exception
  chained, and `dialogue.py` turns them into a recoverable reply (test N03).
- **Unknown values never satisfy a filter.** Year or pages equal to 0 are rejected when a year/page filter is
  set, which is the safe choice for imported catalogues.
- **Hard filters and personalisation are separate.** `Filters` removes books, and `Hit.boost` only re-ranks, so
  a remembered preference can never resurrect a filtered-out book.

## Findings

| # | Location | Finding | Severity | Status |
|---|---|---|---|---|
| 1 | `load_or_build` | The index file is named after the encoder type (`books_minilm.faiss`) and staleness was judged by the catalogue fingerprint only. Changing `BF_MODEL` to another model of the same type, for example another 384-dimension sentence-transformer, silently reused vectors produced by the previous model, giving wrong rankings with no error. | High (silent wrong results) | **Fixed** in commit `d67be8e`: `load_or_build` also compares the model name stored in the metadata. Tests in `tests/test_index.py` fail before the fix and pass after it. |
| 2 | `search`, line 155 | The whole index is scored (`ntotal`) and filters are applied afterwards in Python. This guarantees filters never starve the result list (noted in the code comment) but costs O(N) per query. | Low for the 60-book test catalogue, would matter for a large live catalogue | Open. Possible later change: FAISS `IDSelector` or a larger candidate pool. |
| 3 | `Filters.describe`, line 66 onwards | `describe()` tests `if self.min_year:` (truthiness) while `accepts()` tests `is not None`. A constraint of 0 is applied but not shown to the user. | Cosmetic. 0 means "unknown" in this data model, so it is rarely set. | Open. |
| 4 | `Hit.final`, line 89-90 | `final = score + boost` adds an absolute boost (`genre_boost` 0.05, `author_boost` 0.08 in `config.py`). Cosine scores from MiniLM and from the spaCy fallback have different spreads, so the same boost reorders results more with one encoder than the other. | Design note | Open. Measured in `scripts/eval_memory.py` for the active encoder. |
| 5 | `load_or_build` line 138, `search` line 156 | Both catch `Exception`. This is deliberate for robustness, and the search path chains the original error, but a programming error would be reported as "Vector search failed" or as an unreadable index. | Low | Open. The log lines keep the original message. |

## Checks run during the review
- `tests/test_index.py` (new): the index is reloaded when nothing changed, and rebuilt when the model name
  differs (finding 1). The second test failed (`'loaded' == 'built'`) before the fix.
- The tests that need a real encoder (N03, N04, T07) are re-run in Colab together with the full suite; see
  `evidence/test_results.txt` after regeneration.

## Conclusion
`index.py` is clear and appropriately small for the scope. The one defect that affected correctness
(finding 1) is fixed and covered by tests. Findings 2-5 are documented limits and are not needed for the
Phase I success criteria.
