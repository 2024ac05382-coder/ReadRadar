"""Unit and integration tests for the memory capability (L5).

Covers the two distinct mechanisms in memory.py:
  * SessionState    - short-term working memory for one conversation
  * PreferenceStore - long-term SQLite preferences (explicit vs implicit, per user, persistent)
They do not need a real encoder: agent-level tests use the deterministic fake index from conftest.
"""
from __future__ import annotations

import sqlite3

import pytest

from bookfinder.config import Settings
from bookfinder.dialogue import BookFinderAgent
from bookfinder.memory import PreferenceStore, Profile, SessionState


@pytest.fixture
def store(tmp_path):
    return PreferenceStore(tmp_path / "mem.sqlite")


def _agent(catalogue, index, store, tmp_path, user="tester"):
    return BookFinderAgent(Settings(), catalogue, index, store, user, log_path=tmp_path / "log.jsonl")


# ---------------------------------------------------------------- PreferenceStore
def test_explicit_statement_overwrites_earlier_polarity(store):
    store.set_explicit("u", "genre", "Horror", 1, 2.0)
    assert "Horror" in store.profile("u").liked_genres
    store.set_explicit("u", "genre", "Horror", -1, 2.0)      # the user changes their mind
    p = store.profile("u")
    assert "Horror" in p.disliked_genres and "Horror" not in p.liked_genres


def test_dislike_can_be_flipped_back_to_like(store):
    store.set_explicit("u", "author", "Edgar Vance", -1, 2.0)
    store.set_explicit("u", "author", "Edgar Vance", 1, 2.0)
    p = store.profile("u")
    assert p.liked_authors == {"Edgar Vance": 2.0} and not p.disliked_authors


def test_implicit_interest_accumulates_weight(store):
    for _ in range(3):
        assert store.add_implicit("u", "genre", "Mystery", 0.5) is True
    assert store.profile("u").liked_genres["Mystery"] == 1.5


def test_explicit_like_resets_implicit_weight(store):
    store.add_implicit("u", "genre", "Mystery", 0.5)
    store.add_implicit("u", "genre", "Mystery", 0.5)
    store.set_explicit("u", "genre", "Mystery", 1, 2.0)
    assert store.profile("u").liked_genres["Mystery"] == 2.0   # reset, not 1.0 + 2.0


def test_authors_and_genres_are_stored_separately(store):
    store.set_explicit("u", "genre", "Romance", 1, 2.0)
    store.set_explicit("u", "author", "Romance", -1, 2.0)      # same value, different kind
    p = store.profile("u")
    assert "Romance" in p.liked_genres and "Romance" in p.disliked_authors


def test_profiles_are_isolated_per_user(store):
    store.set_explicit("alice", "genre", "Fantasy", 1, 2.0)
    store.set_explicit("bob", "genre", "Fantasy", -1, 2.0)
    assert "Fantasy" in store.profile("alice").liked_genres
    assert "Fantasy" in store.profile("bob").disliked_genres
    assert store.profile("carol").is_empty()


def test_preferences_persist_across_store_instances(tmp_path):
    db = tmp_path / "persist.sqlite"
    PreferenceStore(db).set_explicit("u", "genre", "Thriller", 1, 2.0)
    again = PreferenceStore(db)                                  # a "new session": new connection
    assert again.profile("u").liked_genres == {"Thriller": 2.0}


def test_forget_deletes_only_the_given_user(store):
    store.set_explicit("alice", "genre", "Fantasy", 1, 2.0)
    store.set_explicit("alice", "author", "Edgar Vance", -1, 2.0)
    store.set_explicit("bob", "genre", "Horror", 1, 2.0)
    assert store.forget("alice") == 2
    assert store.profile("alice").is_empty()
    assert "Horror" in store.profile("bob").liked_genres


def test_forget_on_empty_profile_returns_zero(store):
    assert store.forget("nobody") == 0


def test_schema_rejects_invalid_rows(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.set_explicit("u", "genre", "Horror", 0, 1.0)       # polarity must be -1 or +1
    with pytest.raises(sqlite3.IntegrityError):
        store.set_explicit("u", "title", "Dune", 1, 1.0)         # kind must be genre or author


# ---------------------------------------------------------------- Profile
def test_profile_top_items_are_ordered_by_weight():
    p = Profile(liked_genres={"A": 0.5, "B": 2.0, "C": 1.0}, liked_authors={"X": 1.0, "Y": 3.0})
    assert p.top_genres(2) == ["B", "C"]
    assert p.top_authors(1) == ["Y"]


def test_profile_emptiness_and_serialisation():
    assert Profile().is_empty()
    p = Profile(disliked_genres={"Horror", "Romance"})
    assert not p.is_empty()
    assert p.to_dict()["disliked_genres"] == ["Horror", "Romance"]   # sorted, JSON-friendly


# ---------------------------------------------------------------- SessionState
def test_session_history_is_bounded():
    s = SessionState("u", max_turns=3)
    for i in range(20):
        s.add_turn("user", f"message {i}")
    assert len(s.history) == 6                                        # max_turns * 2
    assert s.history[-1] == ("user", "message 19")


def test_session_snapshot_reports_context():
    s = SessionState("u")
    s.turn, s.last_query, s.last_results = 2, "dragons", ["B006"]
    s.shown_ids |= {"B006"}
    snap = s.snapshot()
    assert snap["last_query"] == "dragons" and snap["last_results"] == ["B006"] and snap["shown"] == 1


# ---------------------------------------------------------------- agent-level memory behaviour
def test_new_session_resets_short_term_but_keeps_long_term_memory(catalogue, fake_index, store, tmp_path):
    a = _agent(catalogue, fake_index({}), store, tmp_path)
    a.handle("I love fantasy")
    a.state.last_query = "dragons"
    first_session = a.session_id
    a.new_session()
    assert a.session_id != first_session
    assert a.state.last_query is None and a.state.turn == 0           # short-term memory cleared
    assert "Fantasy" in store.profile("tester").liked_genres          # long-term memory kept


def test_show_and_forget_preferences_through_the_agent(catalogue, fake_index, store, tmp_path):
    a = _agent(catalogue, fake_index({}), store, tmp_path)
    a.handle("I love fantasy and I don't like horror")
    r = a.handle("what do you remember about me?")
    assert r.action == "show_prefs" and "Fantasy" in r.text and "Horror" in r.text
    r = a.handle("forget my preferences")
    assert r.action == "forget"
    assert store.profile("tester").is_empty()


# ---------------------------------------------------------------- withdrawing a single preference
def test_remove_deletes_only_the_named_preference(store):
    store.set_explicit("u", "genre", "Horror", -1, 2.0)
    store.set_explicit("u", "genre", "Fantasy", 1, 2.0)
    assert store.remove("u", "genre", "Horror") is True
    p = store.profile("u")
    assert "Horror" not in p.disliked_genres and "Fantasy" in p.liked_genres
    assert store.remove("u", "genre", "Horror") is False      # nothing left to remove
    assert store.remove("other", "genre", "Fantasy") is False  # other users are untouched


def test_withdrawn_dislike_stops_filtering_in_the_same_conversation(catalogue, fake_index, store, tmp_path):
    idx = fake_index({"haunted": {"B031": 0.60, "B015": 0.50, "B025": 0.10}})
    a = _agent(catalogue, idx, store, tmp_path)
    a.handle("I don't like horror")
    r = a.handle("a haunted house story")
    assert "B031" not in r.data["results"]                    # the Horror book scores best but is hidden
    r = a.handle("I don't mind horror anymore")
    assert r.action == "unset_pref" and r.data["removed"] == ["Horror"]
    assert "Horror" not in store.profile("tester").disliked_genres
    r = a.handle("more")                                      # the old filters must not re-apply the dislike
    assert "B031" in r.data["results"]


def test_withdrawing_keeps_other_preferences(catalogue, fake_index, store, tmp_path):
    a = _agent(catalogue, fake_index({}), store, tmp_path)
    a.handle("I love fantasy and I don't like horror")
    a.handle("forget my love of fantasy")
    p = store.profile("tester")
    assert "Fantasy" not in p.liked_genres and "Horror" in p.disliked_genres


def test_withdrawing_something_not_stored_changes_nothing(catalogue, fake_index, store, tmp_path):
    a = _agent(catalogue, fake_index({}), store, tmp_path)
    a.handle("I love fantasy")
    r = a.handle("I don't mind horror anymore")
    assert r.action == "unset_pref" and r.data["removed"] == [] and r.data["not_stored"] == ["Horror"]
    assert "didn't have anything saved" in r.text
    assert "Fantasy" in store.profile("tester").liked_genres


def test_store_can_be_used_from_another_thread(tmp_path):
    """Regression: the web UI creates the store in one handler thread and writes to it from another."""
    import threading
    s = PreferenceStore(tmp_path / "t.sqlite")
    errors = []

    def work():
        try:
            s.set_explicit("u", "genre", "Sci-Fi", 1, 1.0)
        except Exception as exc:       # sqlite3.ProgrammingError before the fix
            errors.append(exc)
    t = threading.Thread(target=work); t.start(); t.join()
    assert errors == [] and "Sci-Fi" in s.profile("u").liked_genres
    s.conn.close()
