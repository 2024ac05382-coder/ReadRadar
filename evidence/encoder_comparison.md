# Encoder and indexed-text comparison (60 books, 32 labelled queries)

Exact cosine search over normalised vectors (equivalent to FAISS `IndexFlatIP`). Same queries as `evidence/retrieval_eval.md`.

| Model | Indexed text | Dim | Hit@1 | Hit@3 | MRR@5 | Hit@3 [overlap] | Hit@3 [paraphrase] | Median query encode (ms) |
|---|---|---|---|---|---|---|---|---|
| MiniLM | description only | 384 | 0.94 | 1.00 | 0.97 | 1.00 | 1.00 | 21.0 |
| MiniLM | title+genre+description (current) | 384 | 0.97 | 0.97 | 0.97 | 0.96 | 1.00 | 21.0 |
| MiniLM | title+author+genre+description | 384 | 0.94 | 0.97 | 0.95 | 0.96 | 1.00 | 21.0 |
| BGE | description only | 384 | 0.94 | 1.00 | 0.97 | 1.00 | 1.00 | 43.3 |
| BGE | title+genre+description (current) | 384 | 0.97 | 1.00 | 0.98 | 1.00 | 1.00 | 43.3 |
| BGE | title+author+genre+description | 384 | 0.94 | 0.97 | 0.95 | 0.96 | 1.00 | 43.3 |
| E5 | description only | 384 | 0.91 | 1.00 | 0.95 | 1.00 | 1.00 | 36.9 |
| E5 | title+genre+description (current) | 384 | 0.97 | 1.00 | 0.98 | 1.00 | 1.00 | 36.9 |
| E5 | title+author+genre+description | 384 | 0.94 | 1.00 | 0.96 | 1.00 | 1.00 | 36.9 |

**Best by Hit@3 then MRR: BGE with 'title+genre+description (current)' (Hit@3 1.00, MRR 0.98). Current default (MiniLM, current text): Hit@3 0.97, MRR 0.97.**

With only 32 queries one query changes Hit@3 by 0.03, so treat small differences as noise.
