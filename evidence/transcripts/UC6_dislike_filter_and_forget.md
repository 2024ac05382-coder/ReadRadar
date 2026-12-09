# UC6_dislike_filter_and_forget

- Executed: 2026-12-09 15:54:56 on Python 3.13.18
- Encoder: `minilm` | catalogue: 60 books | user: `demo_uc6`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC6_dislike_filter_and_forget.txt`)
- Transcript is unedited program output.

```text
# UC6 - Negative preference memory (L5) filters retrieval (L6); explicit request overrides; forget
You: I don't like horror
Bot: Got it - I'll remember that you'd rather avoid Horror. Ask me for a recommendation whenever you're ready.
     <action=set_pref | 15.6 ms>

You: a haunted house with whispering walls
Bot: I skipped 3 better-matching books because you told me you'd rather avoid Horror (ask for it by name to include it). That could fit a few different kinds of books: (1) Mystery, (2) Fantasy, (3) Children's. Which would you prefer? (Reply with a number or genre, or 'any'.)
     <action=clarify_genre | 137.1 ms>

You: something scary in an old house
Bot: Great - Horror it is. Note: you told me you'd rather avoid Horror, but you asked for it this time, so I've included it.
Here's what I found:
1. The Hollow House - Edgar Vance (Horror, 2016, 312 pp)  [match 0.68]
   why: mentions 'house', 'whispering', 'walls'
2. The Dollmaker's Attic - Nora Blackwood (Horror, 2021, 269 pp)  [match 0.51]
   why: mentions 'haunted'
3. Night Shift at Ward Nine - Nora Blackwood (Horror, 2022, 301 pp)  [match 0.43]
   why: closest in meaning to your request
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 64.6 ms>

You: forget my preferences
Bot: Done - I've deleted your saved preferences (1 item).
     <action=forget | 20.3 ms>

You: what do you remember about me?
Bot: I don't have any saved preferences for you yet. Tell me something like 'I love mysteries' or 'my favourite author is Hamid Rostami'.
     <action=show_prefs | 1.2 ms>

```
