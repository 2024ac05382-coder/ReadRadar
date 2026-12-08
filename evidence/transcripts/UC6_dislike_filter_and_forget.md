# UC6_dislike_filter_and_forget

- Executed: 2026-12-08 17:52:19 on Python 3.13.18
- Encoder: `spacy-md` | catalogue: 60 books | user: `demo_uc6`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC6_dislike_filter_and_forget.txt`)
- Transcript is unedited program output.

```text
# UC6 - Negative preference memory (L5) filters retrieval (L6); explicit request overrides; forget
You: I don't like horror
Bot: Got it - I'll remember that you'd rather avoid Horror. Ask me for a recommendation whenever you're ready.
     <action=set_pref | 3.3 ms>

You: a haunted house with whispering walls
Bot: I skipped 1 better-matching book because you told me you'd rather avoid Horror (ask for it by name to include it).
Here's what I found:
1. Money Without Fear - Arjun Malhotra (Self-Help, 2022, 256 pp)  [match 0.19]
   why: closest in meaning to your request
2. The Elephant Who Could Not Sleep - Kabir Shah (Children's, 2017, 40 pp)  [match 0.13]  (weak match)
   why: only loosely related to your request
3. Heir of Ash and Ivory - Clara Whitfield (Fantasy, 2022, 489 pp)  [match 0.12]  (weak match)
   why: only loosely related to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 11.9 ms>

You: something scary in an old house
Bot: Note: you told me you'd rather avoid Horror, but you asked for it this time, so I've included it.
Here's what I found:
1. The Hollow House - Edgar Vance (Horror, 2016, 312 pp)  [match 0.62]
   why: mentions 'old', 'house'
2. Teeth of the Tide - Edgar Vance (Horror, 2019, 287 pp)  [match 0.06]
   why: closest in meaning to your request
3. The Feast of Crows - Edgar Vance (Horror, 2023, 333 pp)  [match 0.03]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 8.3 ms>

You: forget my preferences
Bot: Done - I've deleted your saved preferences (1 item).
     <action=forget | 2.7 ms>

You: what do you remember about me?
Bot: I don't have any saved preferences for you yet. Tell me something like 'I love mysteries' or 'my favourite author is Hamid Rostami'.
     <action=show_prefs | 0.3 ms>

```
