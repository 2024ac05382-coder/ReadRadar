# UC4_preference_memory_across_sessions

- Executed: 2026-12-08 17:52:19 on Python 3.13.18
- Encoder: `spacy-md` | catalogue: 60 books | user: `demo_uc4`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/UC4_preference_memory_across_sessions.txt`)
- Transcript is unedited program output.

```text
# UC4 - Long-term memory (L5): preferences stored, then recalled and applied in a NEW session
You: I love fantasy and my favourite author is Adaeze Okafor
Bot: Got it - I'll remember that you like Fantasy and you like Adaeze Okafor. Ask me for a recommendation whenever you're ready.
     <action=set_pref | 6.1 ms>

You: recommend something
Bot: You didn't specify much, so I used your saved preferences (Fantasy).
Here's what I found:
1. The Ember Crown - Adaeze Okafor (Fantasy, 2017, 512 pp)  [match 0.23]
   why: you like Fantasy; you like Adaeze Okafor
2. Song of the Salt Witch - Adaeze Okafor (Fantasy, 2020, 438 pp)  [match 0.22]
   why: you like Fantasy; you like Adaeze Okafor
3. The Map That Dreamed - Hamid Rostami (Fantasy, 2019, 301 pp)  [match 0.21]
   why: you like Fantasy
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 4.5 ms>

--- NEW SESSION (session=317fa21a): short-term memory cleared, long-term store kept ---
You: hi
Bot: Welcome back! Last time you told me you enjoy Fantasy, Adaeze Okafor. What would you like to read today?
     <action=greet | 0.3 ms>

You: what do you remember about me?
Bot: Here's what I remember (weights in brackets):
  - genres you like: Fantasy (2.0)
  - authors you like: Adaeze Okafor (2.0)
     <action=show_prefs | 0.5 ms>

You: something to read tonight
Bot: You didn't specify much, so I used your saved preferences (Fantasy).
Here's what I found:
1. The Map That Dreamed - Hamid Rostami (Fantasy, 2019, 301 pp)  [match 0.18]
   why: you like Fantasy
2. Song of the Salt Witch - Adaeze Okafor (Fantasy, 2020, 438 pp)  [match 0.17]
   why: you like Fantasy; you like Adaeze Okafor
3. The Ember Crown - Adaeze Okafor (Fantasy, 2017, 512 pp)  [match 0.16]
   why: you like Fantasy; you like Adaeze Okafor
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 5.6 ms>

```
