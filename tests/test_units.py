"""Unit tests for NLU slot extraction, the preference store and output validation."""
from __future__ import annotations

import pytest

from bookfinder.index import Hit
from bookfinder.memory import PreferenceStore
from bookfinder.nlu import NLU
from bookfinder.validation import validate_hits


@pytest.fixture(scope="module")
def nlu(catalogue):
    return NLU(catalogue.genres, catalogue.authors, [b.title for b in catalogue.books])


@pytest.mark.parametrize("text,genres,excl", [
    ("some sci-fi please", {"Science Fiction"}, set()),
    ("I like science fictions", {"Science Fiction"}, set()),      # plural typed by a real user
    ("no more fantasies", set(), {"Fantasy"}),
    ("a whodunit", {"Mystery"}, set()),
    ("anything but not horror", set(), {"Horror"}),
    ("I don't like romance", set(), {"Romance"}),
    ("kids books about dinosaurs", {"Children's"}, set()),
])
def test_genre_slots_and_negation(nlu, text, genres, excl):
    p = nlu.parse(text)
    assert p.slots.genres == genres and p.slots.exclude_genres == excl


def test_author_full_surname_and_typo(nlu):
    assert nlu.parse("books by Anjali Menon").slots.authors == {"Anjali Menon"}
    assert nlu.parse("anything from Halvorsen").slots.authors == {"Tomas Halvorsen"}
    assert nlu.parse("something by raghunatan").slots.authors == {"Meera Raghunathan"}
    assert nlu.parse("a thriller not by Rohan Desai").slots.exclude_authors == {"Rohan Desai"}


def test_year_and_length_slots(nlu):
    s = nlu.parse("only after 2020").slots
    assert s.min_year == 2021
    s = nlu.parse("published before 2018 and under 300 pages").slots
    assert s.max_year == 2017 and s.max_pages == 300
    assert nlu.parse("something recent").slots.min_year == 2021
    assert nlu.parse("a long epic").slots.min_pages == 400


def test_intents(nlu):
    assert nlu.parse("tell me about the second one").intent == "details"
    assert nlu.parse("show more").intent == "more"
    assert nlu.parse("I love fantasy").intent == "set_pref"
    assert nlu.parse("I like stories about dragons").intent == "search"   # no genre/author => search
    assert nlu.parse("what do you remember about me?").intent == "show_prefs"
    assert nlu.parse("reserve it").intent == "reserve"
    assert nlu.parse("forget my preferences").intent == "forget"


def test_vague_request_has_few_content_tokens(nlu):
    assert len(nlu.parse("suggest me a good book").content_tokens) < 2
    assert len(nlu.parse("a slow story about grief and healing").content_tokens) >= 2


def test_implicit_interest_never_overrides_explicit_dislike(tmp_path):
    st = PreferenceStore(tmp_path / "m.sqlite")
    st.set_explicit("u", "genre", "Horror", -1, 2.0)
    assert st.add_implicit("u", "genre", "Horror", 0.5) is False
    assert "Horror" in st.profile("u").disliked_genres
    st.add_implicit("u", "genre", "Fantasy", 0.5)
    st.add_implicit("u", "genre", "Fantasy", 0.5)
    assert st.profile("u").liked_genres["Fantasy"] == 1.0


def test_output_validation_drops_bad_hits(catalogue):
    b1, b2 = catalogue.books[0], catalogue.books[30]
    hits = [Hit(b1, 0.5), Hit(b1, 0.4), Hit(b2, 0.3)]
    clean, problems = validate_hits(hits, catalogue, k=3, blocked_genres={b2.genre}, blocked_authors=set())
    assert [h.book.book_id for h in clean] == [b1.book_id]
    assert any("duplicate" in p for p in problems) and any("blocked" in p for p in problems)


@pytest.mark.parametrize("text,genres", [
    ("I don't mind horror anymore", {"Horror"}),
    ("I no longer avoid horror", {"Horror"}),
    ("stop avoiding thrillers", {"Thriller"}),
    ("forget my love of romance", {"Romance"}),
    ("forget that I like fantasy", {"Fantasy"}),
    ("forget my preferences for mystery", {"Mystery"}),
])
def test_withdrawing_one_preference_is_recognised(nlu, text, genres):
    p = nlu.parse(text)
    assert p.intent == "unset_pref"
    assert (p.slots.genres | p.slots.exclude_genres) == genres


@pytest.mark.parametrize("text,intent", [
    ("forget my preferences", "forget"),                  # no target: still clears everything
    ("I don't like horror", "set_pref"),
    ("I love fantasy", "set_pref"),
    ("I don't mind a short mystery", "search"),           # ordinary request, not a withdrawal
    ("suggest something like horror but gentler", "search"),
])
def test_other_phrasings_are_not_mistaken_for_withdrawals(nlu, text, intent):
    assert nlu.parse(text).intent == intent
