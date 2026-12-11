# Diversification evaluation (minilm, 60 books)

MMR settings: lambda = 0.7, pool = 10, relevance floor = 0.5 x best score, top_k = 3. 32 queries answered with a result list in both modes (10 skipped because at least one mode asked a clarifying question instead of listing books).

| Mode | Hit@3 (labelled queries) | Distinct authors in top 3 | Distinct genres in top 3 | Mean pairwise similarity |
|---|---|---|---|---|
| relevance only (MMR off) | 0.97 (31 labelled queries) | 2.50 | 1.88 | 0.319 |
| MMR on | 0.97 (31 labelled queries) | 2.53 | 1.94 | 0.307 |

**The top-3 list changed in 4 of 32 queries.** Lower pairwise similarity and more distinct authors mean more variety; Hit@3 shows what that costs in relevance.
