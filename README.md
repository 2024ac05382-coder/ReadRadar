# Semantic Library Book Finder (P9)

Conversational AI (S1-26_AIMLCZG521) - Assignment 1, Phase I - Group `<ID>`

A command-line conversational assistant that searches a library catalogue **by meaning**,
**asks clarifying questions** when a request is vague or ambiguous, and **remembers each user's
preferred genres and authors** across sessions.

| Syllabus | Where it lives |
|---|---|
| L1-L3 conversation workflow, controlled output | `nlu.py`, `dialogue.py`, `responder.py`, `validation.py` |
| **L5 Memory** (selected capability 1) | `memory.py` - in-session `SessionState` + persistent SQLite `PreferenceStore` |
| **L6 Semantic retrieval** (selected capability 2) | `embedder.py`, `index.py` - sentence-transformers + FAISS |

## Basic Flow

```mermaid
flowchart TD
    A([User types a message]) --> B[Validate input]
    B --> C[NLU: detect intent and slots]
    C --> D[Memory: read session + saved preferences]
    D --> E[Semantic search: embed query, FAISS match, apply filters]
    E --> F{Request vague or ambiguous?}
    F -- Yes --> G[Ask a clarifying question]
    F -- No --> H[Re-rank by user preferences]
    H --> I[Validate results]
    I --> J[Build reply]
    G --> K
    J --> K[Memory: update session + preferences]
    K --> L[Write trace log]
    L --> M([Show reply to user])
```

## Architecture

![architecture](docs/architecture.png)

Per-turn decision flow, showing where state is read and written: [docs/decision_flow.png](docs/decision_flow.png)

```
user text -> validate_input -> NLU.parse (intent, slots) -> orchestrator
   -> [memory: read SessionState + PreferenceStore]
   -> [retrieval: encode query -> FAISS cosine search -> metadata filters -> preference re-rank]
   -> clarify? (vague / low confidence / ambiguous) -> validate_hits -> template reply
   -> [memory: update session + preferences] -> JSONL trace log
```

## Prerequisites
- Python 3.10+ (tested on 3.13), CPU only, ~1 GB RAM
- Internet on first run to download `all-MiniLM-L6-v2` (~90 MB) from Hugging Face.
  No API keys or paid services.
- Offline machines can use the fallback encoder (`requirements-offline.txt`).

## Setup
```bash
git clone <repo-url> && cd bookfinder
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # or requirements-offline.txt
pip install -e .                                         # optional; otherwise use PYTHONPATH=src
```

## Run
```bash
python -m bookfinder                             # asks for your username in the terminal
python -m bookfinder --user hari                 # skip the prompt; interactive chat (PYTHONPATH=src if not installed)
python -m bookfinder --user hari --script scenarios/UC4_preference_memory_across_sessions.txt
python -m bookfinder --encoder spacy             # force offline fallback encoder
python -m bookfinder --encoder hf-api            # use the Hugging Face Inference API (needs HF_TOKEN)
python -m bookfinder --catalogue tests/fixtures/books.csv --encoder minilm   # offline, reproducible demo
python -m bookfinder --user hari --show-trace    # after each reply print intent, slots, retrieval hits, memory reads/writes
python -m bookfinder --user hari --diversify     # MMR re-ranking: more varied top-3 (see below)
```

### Data source: live book API (no stored catalogue)
The app does **not** keep a book CSV. At query time it calls the Hugging Face datasets-server search API
([Eitanli/goodreads](https://huggingface.co/datasets/Eitanli/goodreads), ~10,000 real books with descriptions):
keywords -> API full-text search (up to 100 candidates) -> candidates embedded by the encoder -> ranked by
cosine similarity -> filters/preferences. Fetched books are cached in memory only for the running session.
Internet is required; if the API is unreachable the bot says search is unavailable.

Limitations of this source: recall is keyword-based (a query with no word overlap with any book text can miss
good matches); no publication year or page counts (so year/page filters match nothing); shelf/copies are
placeholders; authors and titles are only recognised after they have appeared in API results.

For offline work or the tests, a small synthetic CSV lives in `tests/fixtures/books.csv`:
`python -m bookfinder --catalogue tests/fixtures/books.csv` (or `BF_CATALOGUE=...`).

### Web UI
A browser chat interface (Gradio) with a username box and a chat window:
```bash
pip install -r requirements.txt                  # includes gradio
python -m bookfinder.web                         # open http://127.0.0.1:7860  (PYTHONPATH=src if not installed)
python -m bookfinder.web --encoder hf-api --port 8000
python -m bookfinder.web --catalogue tests/fixtures/books.csv --encoder minilm   # offline catalogue
```
Enter a username (saved preferences follow it), then chat. "Switch user" returns to the login box.
Next to the chat the page shows:
- **Last results**: the latest answer as a table (title, author, genre, year, pages, match score, why).
- **What I remember about you**: the saved likes and dislikes, with *Remove selected* (one preference) and
  *Forget everything*.
- **Trace of the last turn**: intent, slots, retrieval hits and memory reads/writes for that turn.
- **Diversify results (MMR)**: a per-user switch (see below).

### Result diversification (MMR, optional)
By default results are ranked by relevance only, which can put near-duplicates side by side (for example two
books by the same author). With `--diversify` (or `BF_DIVERSIFY=1`, or the switch in the web UI) the top candidates are
re-ranked by *maximal marginal relevance*: each pick maximises `lambda * relevance - (1 - lambda) * similarity to the
books already picked` (`BF_MMR_LAMBDA`, default 0.7; 1.0 = plain relevance). Only candidates scoring at least half of
the best score take part, so an irrelevant book is never promoted just for being different. It is off by default.
`python scripts/eval_diversity.py --out evidence/diversity_eval.md` measures its effect on Hit@3, distinct authors and
top-3 similarity.

### Using the Hugging Face API (optional)
By default the model runs locally. To compute embeddings through the Hugging Face Inference API instead
(no local model download), create a token at <https://huggingface.co/settings/tokens> and set it as an
environment variable. Never commit the token to the repo.
```bash
export HF_TOKEN=<your token>                     # Windows PowerShell: $env:HF_TOKEN="<your token>"
python -m bookfinder --user hari --encoder hf-api
```
You can also set `BF_ENCODER=hf-api` instead of passing the flag, and `BF_MODEL` to choose a different
Hugging Face model. The free API may be rate-limited; the first `hf-api` run builds its own index.
See `.env.example` for the available variables.

### Index
(Offline CSV mode only) The first run builds the FAISS index in `index/` (about 1 s); later runs load it. If the catalogue
changes or the index file is corrupt, it is rebuilt automatically.

### Example input / output
```text
You: a cozy whodunit on a tea plantation
Bot: Here's what I found:
1. Poison in the Tea Garden - Anjali Menon (Mystery, 2020, 276 pp)  [match 0.53]
   why: mentions 'cozy', 'tea'
...
You: suggest me a good book
Bot: Happy to help! To narrow it down, what are you in the mood for? ...
You: I love fantasy and my favourite author is Adaeze Okafor
Bot: Got it - I'll remember that you like Fantasy and you like Adaeze Okafor. ...
```
Useful commands inside the chat: `more`, `tell me about #2`, `only after 2020`, `not horror`,
`shorter please`, `what do you remember about me?`, `forget my preferences`, `I don't mind horror anymore`
(removes just that one saved preference), `help`, `quit`.

## Tests and evidence
```bash
python -m pytest -v                                     # use cases, negative/edge, units, memory, index
python scripts/run_scenarios.py                         # regenerates evidence/transcripts + logs
python scripts/eval_retrieval.py --out evidence/retrieval_eval.md   # Hit@1/Hit@3/MRR on 32 queries
python scripts/eval_memory.py --out evidence/memory_eval.md          # personalisation lift + dislike compliance (L5)
```
See `evidence/README.md`. Each evidence file states which encoder produced it.

## Repository layout
```
src/bookfinder/   config, catalogue, embedder, index, memory, nlu, dialogue, responder, validation, cli, app
tests/fixtures/   books.csv: 60 synthetic books used only by tests/evidence scripts (the app itself uses the live API)
scenarios/        scripted conversations for the use cases (UC1-UC6, NEG)
tests/            pytest suite (T01-T07, N01-N09, unit tests)
eval/             labelled retrieval queries
scripts/          run_scenarios.py, eval_retrieval.py
docs/             architecture diagrams (.dot source, .png, .svg)
evidence/         generated transcripts, logs, test results, retrieval evaluation
report/           technical report PDF
```

## Limitations (Phase I)
- Rule-based NLU: unusual phrasings of follow-ups (e.g. "the one about the witch") are not resolved.
- Similarity thresholds (low confidence, ambiguity) are per-encoder constants calibrated on a
  60-book catalogue; they need re-tuning for a larger catalogue.
- The offline fallback encoder needs some word overlap; pure paraphrases (Hit@3 6/8) are weaker than with MiniLM.
- English only; no reservations (out of scope; planned for Phase II with hybrid BM25 + vector search).
- Single-user CLI; the SQLite store is not designed for concurrent writers.

## Team ownership
See `CONTRIBUTIONS.md`.

## Data and safety
All catalogue entries are synthetic. No personal data, credentials or external actions.
Memory stores only genre/author preferences under a user-chosen id; `forget my preferences` deletes them.
