# UC3_clarify_ambiguous_request

- Executed: 2026-12-08 17:52:19 on Python 3.13.18
- Encoder: `spacy-md` | catalogue: 60 books | user: `demo_uc3`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC3_clarify_ambiguous_request.txt`)
- Transcript is unedited program output.

```text
# UC3 - Ambiguous request: near-tied hits from >=3 genres -> bot asks which genre (L6 + L1-L3).
# Note: whether a query is ambiguous depends on the encoder's scores; tests/test_use_cases.py::T03
# verifies the same logic deterministically with a fixed-score encoder.
You: a book about winter and snow
Bot: That could fit a few different kinds of books: (1) Popular Science, (2) Mystery, (3) Romance. Which would you prefer? (Reply with a number or genre, or 'any'.)
     <action=clarify_genre | 5.9 ms>

You: 2
Bot: Great - Mystery it is.
Here's what I found:
1. Footprints in the Snow - Anjali Menon (Mystery, 2022, 291 pp)  [match 0.18]
   why: mentions 'snow'
2. Poison in the Tea Garden - Anjali Menon (Mystery, 2020, 276 pp)  [match 0.06]
   why: closest in meaning to your request
3. Death at Lantern Wharf - Tomas Halvorsen (Mystery, 2014, 322 pp)  [match 0.00]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 4.7 ms>

You: only after 2020
Bot: Refining your previous search (genre: Mystery; from 2021).
Here's what I found:
1. Footprints in the Snow - Anjali Menon (Mystery, 2022, 291 pp)  [match 0.18]
   why: mentions 'snow'
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=refine | 4.3 ms>

```
