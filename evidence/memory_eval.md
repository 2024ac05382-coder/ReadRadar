# Memory evaluation (minilm, 60 books, 10 probe queries)

## A. Personalisation lift (stored 'I like G' vs no profile)

| Liked genre | Share of top-3 from genre, no profile | Share with profile | Best original hit still in top-3 |
|---|---|---|---|
| Biography | 0.10 | 0.13 | 10/10 |
| Children's | 0.03 | 0.07 | 10/10 |
| Fantasy | 0.13 | 0.23 | 10/10 |
| Historical Fiction | 0.17 | 0.30 | 10/10 |
| Horror | 0.23 | 0.37 | 10/10 |
| Mystery | 0.13 | 0.30 | 9/10 |
| Popular Science | 0.03 | 0.10 | 10/10 |
| Romance | 0.13 | 0.20 | 10/10 |
| Science Fiction | 0.00 | 0.07 | 10/10 |
| Self-Help | 0.00 | 0.17 | 9/10 |
| Technology | 0.00 | 0.00 | 10/10 |
| Thriller | 0.03 | 0.17 | 10/10 |

**Mean share of top-3 from the liked genre: 0.08 without profile -> 0.17 with profile; original best hit kept in top-3 in 118/120 cases.**

## B. Dislike compliance (stored 'I don't like D', full dialogue agent)

Queries per genre: 42 (probe + labelled retrieval queries). Queries naming the genre are skipped.

| Disliked genre | Answered | Clarifying question | Skipped (names genre) | Disliked-genre books shown |
|---|---|---|---|---|
| Biography | 34 | 8 | 0 | 0 |
| Children's | 36 | 5 | 1 | 0 |
| Fantasy | 37 | 5 | 0 | 0 |
| Historical Fiction | 35 | 7 | 0 | 0 |
| Horror | 36 | 6 | 0 | 0 |
| Mystery | 35 | 6 | 1 | 0 |
| Popular Science | 36 | 6 | 0 | 0 |
| Romance | 36 | 6 | 0 | 0 |
| Science Fiction | 38 | 4 | 0 | 0 |
| Self-Help | 34 | 8 | 0 | 0 |
| Technology | 36 | 5 | 1 | 0 |
| Thriller | 37 | 5 | 0 | 0 |

**Total: 430 answers, 71 clarifying questions, 3 skipped; disliked-genre books shown = 0.**
