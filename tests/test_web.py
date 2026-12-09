"""Tests for the web UI logic (web.py), the structured results in Reply.data and the per-turn trace.

The Gradio widgets are not exercised here; every function the widgets call is plain Python and is tested directly.
"""
from __future__ import annotations

import pytest

from bookfinder import web
from bookfinder.cli import format_trace
from bookfinder.config import Settings
from bookfinder.dialogue import BookFinderAgent
from bookfinder.memory import PreferenceStore

SCORES = {"winter": {"B015": 0.50, "B025": 0.20, "B038": 0.10}}


@pytest.fixture
def agent(catalogue, fake_index, tmp_path):
    return BookFinderAgent(Settings(), catalogue, fake_index(SCORES), PreferenceStore(tmp_path / "m.sqlite"),
                           "tester", log_path=None)


# ---------------------------------------------------------------- usernames and sessions
@pytest.mark.parametrize("raw,clean", [("Hari", "hari"), ("  sri_ram-2 ", "sri_ram-2"), ("", "guest"), (None, "guest")])
def test_valid_usernames_are_normalised(raw, clean):
    assert web.clean_username(raw) == clean


@pytest.mark.parametrize("raw", ["a b", "bad!name", "x" * 33, "../etc"])
def test_invalid_usernames_are_rejected(raw):
    assert web.clean_username(raw) is None


def test_start_session_rejects_a_bad_username():
    with pytest.raises(ValueError):
        web.start_session("not valid!", Settings())


def test_each_session_gets_its_own_settings(monkeypatch, agent):
    seen = []

    def fake_build(user, settings, log_path=None, **kw):
        seen.append((user, settings))
        agent.s = settings
        return agent

    monkeypatch.setattr(web, "build_agent", fake_build)
    base = Settings()
    a1, hist = web.start_session("Hari", base, diversify=True)
    web.start_session("sriram", base, diversify=False)
    assert seen[0][0] == "hari" and seen[0][1].diversify is True and seen[1][1].diversify is False
    assert seen[0][1] is not base and seen[0][1] is not seen[1][1]       # copies, never the shared object
    assert base.diversify is False                                       # the shared settings were not touched
    assert hist[0]["role"] == "assistant" and "hari" in hist[0]["content"]


def test_toggle_changes_only_that_agents_settings(agent):
    shared = Settings()
    agent.s = shared
    web.set_diversify(agent, True)
    assert agent.s.diversify is True and shared.diversify is False
    web.set_diversify(None, True)                                        # no agent yet: must not crash


# ---------------------------------------------------------------- chat turns and the results table
def test_empty_message_changes_nothing(agent):
    history = [{"role": "assistant", "content": "hi"}]
    assert web.chat_turn(agent, "   ", history) == (history, None)
    assert web.chat_turn(None, "hello", history) == (history, None)
    assert web.chat_turn(agent, None, history) == (history, None)


def test_a_turn_appends_two_messages_and_a_results_table(agent):
    history, table = web.chat_turn(agent, "a quiet winter story", [])
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert table is not None and 1 <= len(table) <= agent.s.top_k
    assert all(len(row) == len(web.TABLE_HEADERS) for row in table)
    assert table[0][1] == "Footprints in the Snow" and table[0][0] == 1


def test_replies_without_results_leave_the_table_alone(agent):
    _, table = web.chat_turn(agent, "forget my preferences", [])
    assert table is None


# ---------------------------------------------------------------- structured results (Reply.data["hits"])
def test_hits_carry_every_field_the_ui_needs(agent):
    r = agent.handle("a quiet winter story")
    first = r.data["hits"][0]
    assert set(first) == {"book_id", "title", "author", "genre", "year", "pages", "score", "boost", "final",
                          "weak", "reasons"}
    assert first["book_id"] == r.data["results"][0] == "B015"
    assert isinstance(first["reasons"], list) and first["reasons"]
    assert [h["book_id"] for h in r.data["hits"]] == r.data["results"]


def test_hit_data_matches_the_printed_reply(agent):
    r = agent.handle("a quiet winter story")
    for h in r.data["hits"]:
        assert h["title"] in r.text and f"{h['final']:.2f}" in r.text


# ---------------------------------------------------------------- memory panel
def test_memory_rows_and_choices(agent):
    agent.handle("I love fantasy and I don't like horror")
    rows = web.memory_rows(agent)
    assert ["genre", "Fantasy", "likes", 2.0] in rows
    assert ["genre", "Horror", "avoids", ""] in rows
    assert set(web.memory_choices(agent)) == {"genre: Fantasy", "genre: Horror"}
    assert web.memory_rows(None) == []


def test_remove_one_preference_keeps_the_others(agent):
    agent.handle("I love fantasy and I don't like horror")
    assert web.remove_preference(agent, "genre: Horror") is True
    assert web.memory_choices(agent) == ["genre: Fantasy"]
    assert web.remove_preference(agent, "genre: Horror") is False        # already gone
    assert web.remove_preference(agent, "nonsense") is False
    assert web.remove_preference(agent, None) is False
    assert web.remove_preference(agent, "title: Dune") is False          # only genres and authors are stored


def test_forget_everything(agent):
    agent.handle("I love fantasy and I don't like horror")
    assert web.forget_all(agent) == 2
    assert web.memory_rows(agent) == []
    assert web.forget_all(None) == 0


# ---------------------------------------------------------------- trace panel / --show-trace
def test_trace_after_a_turn_describes_what_happened(agent):
    assert web.trace_view(agent) == {}                                   # nothing yet
    agent.handle("a quiet winter story")
    t = web.trace_view(agent)
    assert t["intent"] == "search" and t["action"] == "recommend" and t["input"] == "a quiet winter story"
    assert t["retrieval"]["raw_hits"] and "memory_reads" in t and "memory_writes" in t
    assert web.trace_view(None) == {}


def test_trace_records_memory_writes(agent):
    agent.handle("I love fantasy")
    t = web.trace_view(agent)
    assert t["action"] == "set_pref" and t["memory_writes"][0]["op"] == "set_explicit"


def test_trace_is_json_serialisable(agent):
    import json
    agent.handle("a quiet winter story")
    json.dumps(web.trace_view(agent))


def test_cli_trace_formatting(agent):
    agent.handle("a quiet winter story")
    text = format_trace(agent.last_trace)
    assert "intent=search" in text and "raw_hits=" in text and text.count("trace>") >= 4


# ------------------------------------------------------------- HTML rendering
def test_results_html_empty_state_and_cards():
    assert "No results yet" in web.results_html(None)
    rows = [[1, "Dune", "Frank", "Sci-Fi", 1965, 412, "0.73", "matches 'desert'; liked genre"]]
    out = web.results_html(rows)
    assert "Dune" in out and "md-result" in out and "width:73%" in out
    assert out.count('class="md-why"') == 2


def test_results_html_escapes_markup():
    out = web.results_html([[1, "<script>x</script>", "A&B", "G", "", "", "0.50 (weak)", "<b>why</b>"]])
    assert "<script>" not in out and "&lt;script&gt;" in out and "A&amp;B" in out and "&lt;b&gt;" in out
    assert "md-bar weak" in out


def test_memory_html_groups_likes_and_avoids():
    out = web.memory_html([["genre", "Fantasy", "likes", 2.0], ["author", "X <y>", "avoids", ""]])
    assert "Likes" in out and "Avoids" in out and "X &lt;y&gt;" in out and "2.0" in out
    assert "Nothing saved yet" in web.memory_html([])


def test_chat_html_escapes_formats_and_orders_newest_first_in_markup():
    hist = [{"role": "user", "content": "hi <b>"}, {"role": "assistant", "content": "**Dune**\nline2"}]
    out = web.chat_html(hist)
    assert "&lt;b&gt;" in out and "<b>Dune</b>" in out and "<br>" in out
    assert out.index("md-msg bot") < out.index("md-msg user")     # column-reverse shows newest at the bottom
    assert "Ask me for a book" in web.chat_html([])


def test_icons_are_inline_svg_and_all_defined():
    for name in web.ICONS:
        assert web.ico(name).startswith("<svg") and web.ICONS[name] in web.ico(name)
