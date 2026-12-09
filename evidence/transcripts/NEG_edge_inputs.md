# NEG_edge_inputs

- Executed: 2026-12-09 15:54:55 on Python 3.13.18
- Encoder: `minilm` | catalogue: 60 books | user: `demo_neg`
- Command: `python scripts/run_scenarios.py` (script: `scenarios/NEG_edge_inputs.txt`)
- Transcript is unedited program output.

```text
# Negative / edge inputs (empty and over-long inputs are covered in tests/test_negative_edge.py)
You: !!! ???
Bot: I couldn't find any words in that message. Please describe the kind of book you want.
     <action=reject_input | 0.2 ms>

You: xqzt blorf wibble
Bot: I couldn't find a strong match for that in our catalogue. Could you describe the plot, setting or mood a bit more? The closest I have are 'The Codebreaker's Daughter' (Historical Fiction), 'Poison in the Tea Garden' (Mystery).
     <action=clarify_low_confidence | 135.9 ms>

You: tell me about #9
Bot: I haven't shown you any books yet - tell me what you'd like to read first.
     <action=details_error | 10.1 ms>

You: a thriller by Rohan Desai published before 2010
Bot: I couldn't find any book matching all of: genre: Thriller; author: Rohan Desai; up to 2009. Try relaxing one of those constraints.
     <action=no_match | 90.6 ms>

You: introduction to python programming for beginners
Bot: Here's what I found:
1. Python from Scratch - Ishaan Kulkarni (Technology, 2020, 420 pp)  [match 0.79]
   why: mentions 'python', 'beginners'
2. Machine Learning in Practice - Ishaan Kulkarni (Technology, 2022, 478 pp)  [match 0.32]
   why: mentions 'python'
3. Talking Machines - Neha Bhatt (Technology, 2023, 365 pp)  [match 0.22]
   why: mentions 'introduction'
Say 'more' for other options, 'tell me about #2' for details, or refine (e.g. 'only after 2020').
     <action=recommend | 77.3 ms>

You: reserve the first one
Bot: Reservations aren't supported in this version - I can only search the catalogue and remember your preferences. Please reserve at the issue desk or library portal. 'Python from Scratch' is on shelf TE-KUL-01 (4 copies).
     <action=out_of_scope | 1.5 ms>

You: quit
Bot: Goodbye! Your reading preferences are saved for next time.
     <action=quit | 3.6 ms>

```
