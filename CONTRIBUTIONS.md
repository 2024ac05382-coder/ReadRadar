# Contribution matrix (fill in before submission)

Suggested split into four meaningful technical areas. Each member commits their own files
from their own GitHub account, so `git log --author` matches this table. Replace every `[ ]`.

| Member | Reg. No. | Technical responsibility | Source files / functions | Tests owned | Cross-module review | Commit IDs | Video (mm:ss-mm:ss) | Challenge resolved |
|---|---|---|---|---|---|---|---|---|
| 1 [ ] | [ ] | Input processing & NLU (L1-L3): validation, intents, slots, negation, fuzzy author match | `nlu.py` (`NLU.parse`, `_genres`, `_authors`, `_numbers`), `validation.py` (`validate_input`) | `test_units.py` (NLU), N01, N02 | reviews `dialogue.py` | [ ] | [ ] | e.g. "not horror" was read as a request for horror -> negation window before slot match |
| 2 [ ] | [ ] | Semantic retrieval (L6): catalogue, encoders, FAISS index, retrieval evaluation | `catalogue.py`, `embedder.py` (`MiniLMEncoder`, `SpacyVectorEncoder`), `index.py` (`BookIndex`, `Filters`), `scripts/eval_retrieval.py`, `data/books.csv` | T01, T07, N04, N07 | reviews `memory.py` | [ ] | [ ] | e.g. offline vectors ranked short children's books top -> SIF weighting + TF-IDF blend |
| 3 [ ] | [ ] | Memory (L5): session state, SQLite preference store, personalised re-ranking, dislike filtering | `memory.py` (`SessionState`, `PreferenceStore`, `Profile`), `dialogue.py` (`_personalise`, `_set_pref`, `_details` memory writes) | T04, T06, N09, implicit/explicit unit test | reviews `index.py` | [ ] | [ ] | e.g. implicit interest overwrote an explicit dislike -> polarity check in `add_implicit` |
| 4 [ ] | [ ] | Dialogue orchestration & integration: goal/action loop, clarification policy, responder, CLI, logging, scenarios | `dialogue.py` (`handle`, `_decide`, `_run`, `_refine`, `_more`, `_resolve_pending`), `responder.py`, `cli.py`, `app.py`, `scripts/run_scenarios.py` | T02, T03, T05, N03, N05, N06, N08 | reviews `nlu.py` | [ ] | [ ] | e.g. "more" after the last page wiped the result list -> state restored on exhaustion |

## Individual AI-use declarations
Each member: tool(s) used, for what, which parts were generated or adapted, and what you changed, tested and verified.

- Member 1: [ ]
- Member 2: [ ]
- Member 3: [ ]
- Member 4: [ ]
