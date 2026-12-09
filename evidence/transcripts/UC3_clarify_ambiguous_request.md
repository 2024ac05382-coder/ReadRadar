# UC3_clarify_ambiguous_request

- Executed: 2026-12-09 15:54:55 on Python 3.13.18
- Encoder: `minilm` | catalogue: 60 books | user: `demo_uc3`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC3_clarify_ambiguous_request.txt`)
- Transcript is unedited program output.

```text
# UC3 - Ambiguous request: near-tied hits from >=3 genres -> bot asks which genre (L6 + L1-L3).
# Note: whether a query is ambiguous depends on the encoder's scores; tests/test_use_cases.py::T03
# verifies the same logic deterministically with a fixed-score encoder.
# Query chosen by probing the default MiniLM encoder: its top hits are Horror 0.42, Fantasy 0.41 and
# Historical Fiction 0.37 (within the 0.06 ambiguity window). The earlier query 'a book about winter and
# snow' is ambiguous for the spaCy fallback but not for MiniLM (Mystery 0.43, Thriller 0.41, then 0.32).
You: a family secret that comes to light
Bot: That could fit a few different kinds of books: (1) Horror, (2) Fantasy, (3) Historical Fiction. Which would you prefer? (Reply with a number or genre, or 'any'.)
     <action=clarify_genre | 73.3 ms>

You: 2
Bot: Great - Fantasy it is.
Here's what I found:
1. The Clockwork Forest - Hamid Rostami (Fantasy, 2015, 367 pp)  [match 0.41]
   why: closest in meaning to your request
2. Heir of Ash and Ivory - Clara Whitfield (Fantasy, 2022, 489 pp)  [match 0.26]
   why: closest in meaning to your request
3. The Map That Dreamed - Hamid Rostami (Fantasy, 2019, 301 pp)  [match 0.23]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 75.9 ms>

You: only after 2020
Bot: Refining your previous search (genre: Fantasy; from 2021).
Here's what I found:
1. Heir of Ash and Ivory - Clara Whitfield (Fantasy, 2022, 489 pp)  [match 0.26]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=refine | 52.2 ms>

```
