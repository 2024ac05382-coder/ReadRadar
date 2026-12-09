| Scenario | Turns | Actions taken | Median latency (ms) |
|---|---|---|---|
| NEG_edge_inputs | 7 | reject_input, clarify_low_confidence, details_error, no_match, recommend, out_of_scope, quit | 10.1 |
| UC1_semantic_search | 4 | greet, recommend, recommend, details | 80.9 |
| UC2_clarify_vague_request | 3 | clarify_topic, recommend, details | 40.4 |
| UC3_clarify_ambiguous_request | 3 | clarify_genre, recommend, refine | 73.3 |
| UC4_preference_memory_across_sessions | 5 | set_pref, recommend, greet, show_prefs, recommend | 29.1 |
| UC5_multiturn_refinement | 5 | recommend, refine, details, more, show_prefs | 66.9 |
| UC6_dislike_filter_and_forget | 5 | set_pref, clarify_genre, recommend, forget, show_prefs | 20.3 |
