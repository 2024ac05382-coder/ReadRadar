# UC1_semantic_search

- Executed: 2026-12-09 15:54:55 on Python 3.13.18
- Encoder: `minilm` | catalogue: 60 books | user: `demo_uc1`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC1_semantic_search.txt`)
- Transcript is unedited program output.

```text
# UC1 - Semantic search by meaning (L6). No title/author keywords are given.
You: hello
Bot: Hello! I'm the library book finder. Describe the kind of book you're after and I'll search the catalogue by meaning. Type 'help' for examples.
     <action=greet | 0.9 ms>

You: a cozy whodunit on a tea plantation
Bot: Here's what I found:
1. Poison in the Tea Garden - Anjali Menon (Mystery, 2020, 276 pp)  [match 0.64]
   why: mentions 'cozy', 'tea'
2. Footprints in the Snow - Anjali Menon (Mystery, 2022, 291 pp)  [match 0.29]
   why: closest in meaning to your request
3. Death at Lantern Wharf - Tomas Halvorsen (Mystery, 2014, 322 pp)  [match 0.28]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 80.9 ms>

You: an engineer alone on a damaged space station
Bot: Here's what I found:
1. The Quiet Orbit - Meera Raghunathan (Science Fiction, 2019, 342 pp)  [match 0.47]
   why: mentions 'engineer', 'space', 'station'
2. The Rocket Woman - Priya Venkatesh (Biography, 2017, 344 pp)  [match 0.25]
   why: mentions 'engineer'
3. The Locked Library - Victor Ashdown (Mystery, 2016, 344 pp)  [match 0.21]  (weak match)
   why: only loosely related to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 85.0 ms>

You: tell me about the first one
Bot: The Quiet Orbit by Meera Raghunathan
Genre: Science Fiction | Published: 2019 | 342 pages | 3 copies on shelf SF-RAG-01
A lone engineer aboard a failing space station must repair the life-support system while an artificial intelligence slowly reveals it has been hiding the crew's real mission among the stars.
(Noted your interest in Science Fiction and Meera Raghunathan - I'll factor that into future suggestions.)
     <action=details | 52.0 ms>

```
