"""Functional tests T01-T07: one per use case (UC1-UC6) plus the retrieval success criterion.
IDs match the test-result table in the report."""
from __future__ import annotations

import csv
from pathlib import Path


def genres_of(agent, ids):
    return {agent.catalogue.by_id[i].genre for i in ids}


def test_T01_uc1_semantic_search_by_meaning(make_agent):
    a = make_agent()
    r = a.handle("a cozy whodunit on a tea plantation")
    assert r.action == "recommend"
    assert "B013" in r.data["results"]
    r = a.handle("an engineer alone on a damaged space station")
    assert "B001" in r.data["results"]


def test_T02_uc2_vague_request_triggers_clarifying_question(make_agent):
    a = make_agent()
    r = a.handle("suggest me a good book")
    assert r.action == "clarify_topic"
    assert a.state.pending["type"] == "need_topic"
    r = a.handle("mystery")
    assert r.action == "recommend"
    assert genres_of(a, r.data["results"]) == {"Mystery"}
    assert a.state.pending is None


def test_T03_uc3_ambiguous_request_asks_which_genre(make_agent, fake_index):
    # three near-tied hits from three genres -> must ask; answer "2" must apply that genre
    idx = fake_index({"winter": {"B015": 0.50, "B025": 0.49, "B038": 0.48, "B018": 0.30}})
    a = make_agent(index=idx)
    r = a.handle("a book about winter and snow")
    assert r.action == "clarify_genre"
    options = r.data["options"]
    assert len(options) == 3 and set(options) == {"Mystery", "Romance", "Popular Science"}
    r = a.handle("2")
    assert r.action == "recommend"
    assert genres_of(a, r.data["results"]) == {options[1]}


def test_T03b_memory_resolves_ambiguity_without_asking(make_agent, fake_index):
    idx = fake_index({"winter": {"B015": 0.50, "B025": 0.49, "B038": 0.48}})
    a = make_agent(index=idx)
    a.handle("I love romance")
    r = a.handle("a book about winter and snow")
    assert r.action == "recommend"
    assert "because you told me you like it" in r.text
    assert genres_of(a, r.data["results"]) == {"Romance"}


def test_T04_uc4_preferences_persist_across_sessions(make_agent, tmp_path):
    db = tmp_path / "persist.sqlite"
    a = make_agent(user="hari", db=db)
    r = a.handle("I love fantasy and my favourite author is Adaeze Okafor")
    assert r.action == "set_pref"
    # brand-new agent object = new process/session, same SQLite file
    b = make_agent(user="hari", db=db)
    assert b.state.last_query is None                       # short-term memory is empty
    r = b.handle("what do you remember about me?")
    assert "Fantasy" in r.text and "Adaeze Okafor" in r.text
    r = b.handle("recommend something")
    assert r.action == "recommend"
    assert "saved preferences" in r.text
    assert genres_of(b, r.data["results"]) == {"Fantasy"}
    top_authors = [b.catalogue.by_id[i].author for i in r.data["results"]]
    assert "Adaeze Okafor" in top_authors
    # another user sees nothing
    c = make_agent(user="ravi", db=db)
    assert "don't have any saved preferences" in c.handle("what do you remember about me?").text


def test_T05_uc5_multi_turn_refinement_keeps_context(make_agent):
    a = make_agent()
    r1 = a.handle("chatbots and large language models")
    assert "B054" in r1.data["results"]
    r2 = a.handle("only ones published after 2020")
    assert r2.action == "refine"
    assert all(a.catalogue.by_id[i].year >= 2021 for i in r2.data["results"])
    assert a.state.last_query.startswith("chatbots")          # previous topic carried forward
    shown_before = set(a.state.shown_ids)
    r3 = a.handle("more")
    assert r3.action in ("more", "more_exhausted")
    if r3.action == "more":
        assert not set(r3.data["results"]) & shown_before      # nothing already shown is repeated
    second = a.state.last_results[1] if len(a.state.last_results) > 1 else a.state.last_results[0]
    r4 = a.handle("tell me about the second one" if len(a.state.last_results) > 1 else "tell me about it")
    assert r4.action == "details" and r4.data["book"] == second
    prof = a.store.profile("tester")                           # implicit preference written
    assert a.catalogue.by_id[second].genre in prof.liked_genres


def test_T06_uc6_disliked_genre_is_filtered(make_agent):
    a = make_agent()
    a.handle("I don't like horror")
    r = a.handle("a haunted house with whispering walls")
    assert r.action in ("recommend", "clarify_low_confidence", "clarify_genre")
    if r.action == "recommend":
        assert "Horror" not in genres_of(a, r.data["results"])
    # asking for the genre explicitly overrides the dislike, with a note
    r = a.handle("something scary in an old house")
    assert "you'd rather avoid Horror" in r.text
    assert "Horror" in genres_of(a, r.data["results"])


def test_T06b_naming_a_disliked_genre_after_a_clarifying_question_overrides_it(make_agent, fake_index):
    """Regression for the bug found while fixing T06: a remembered dislike is stored in the filters of a
    pending clarification, so answering the question with that genre used to give 'genre: X; excluding
    genre: X' (no match, no override note)."""
    idx = fake_index({"winter": {"B031": 0.60, "B015": 0.50, "B025": 0.49, "B038": 0.48}})
    a = make_agent(index=idx)
    a.handle("I don't like horror")
    r = a.handle("a book about winter and snow")      # the Horror book scores best but is hidden by the dislike
    assert r.action == "clarify_genre" and "Horror" not in r.data["options"]
    assert "Horror" in a.state.pending["filters"].exclude_genres      # the dislike travels with the question
    r = a.handle("horror")                            # the user names the disliked genre explicitly
    assert r.action == "recommend"
    assert "you'd rather avoid Horror" in r.text
    assert genres_of(a, r.data["results"]) == {"Horror"}


def test_T07_retrieval_quality_meets_success_criterion(real_index):
    rows = list(csv.DictReader(open(Path(__file__).resolve().parents[1] / "eval" / "retrieval_queries.csv")))
    hits3 = 0
    for r in rows:
        ids = [h.book.book_id for h in real_index.search(r["query"], k=3)]
        hits3 += bool(set(r["relevant_ids"].split(";")) & set(ids))
    assert hits3 / len(rows) >= 0.80, f"Hit@3 = {hits3}/{len(rows)}"
