# UC2_clarify_vague_request

- Executed: 2026-12-09 15:54:55 on Python 3.13.18
- Encoder: `minilm` | catalogue: 60 books | user: `demo_uc2`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC2_clarify_vague_request.txt`)
- Transcript is unedited program output.

```text
# UC2 - Vague request -> clarifying question (L1-L3 decision logic) -> answer used to search
You: suggest me a good book
Bot: Happy to help! To narrow it down, what are you in the mood for? You can describe a theme or plot (e.g. 'a heist that goes wrong'), or pick a genre: Biography, Children's, Fantasy, Historical Fiction, Horror, Mystery, Popular Science, Romance, Science Fiction, Self-Help, Technology, Thriller.
     <action=clarify_topic | 3.6 ms>

You: mystery
Bot: Here's what I found:
1. The Locked Library - Victor Ashdown (Mystery, 2016, 344 pp)  [match 0.42]
   why: closest in meaning to your request
2. The Vanishing Curator - Tomas Halvorsen (Mystery, 2018, 298 pp)  [match 0.41]
   why: closest in meaning to your request
3. Death at Lantern Wharf - Tomas Halvorsen (Mystery, 2014, 322 pp)  [match 0.40]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 52.9 ms>

You: tell me about the third one
Bot: Death at Lantern Wharf by Tomas Halvorsen
Genre: Mystery | Published: 2014 | 322 pages | 3 copies on shelf MY-HAL-01
Inspector Ingrid Vale investigates the murder of a harbour master in a fog-bound fishing town where every resident is hiding a secret.
(Noted your interest in Mystery and Tomas Halvorsen - I'll factor that into future suggestions.)
     <action=details | 40.4 ms>

```
