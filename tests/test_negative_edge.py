"""Negative / edge-input tests N01-N09 (IDs match the report)."""
from __future__ import annotations

from bookfinder.index import BookIndex, RetrievalError


def test_N01_empty_and_whitespace_input(make_agent):
    a = make_agent()
    for text in ("", "    ", None, "\x00\x07"):
        r = a.handle(text)
        assert r.action == "reject_input" and r.data["code"] == "EMPTY"
    assert len(a.state.history) == 0          # rejected input never enters conversation memory


def test_N02_overlong_and_symbol_only_input(make_agent):
    a = make_agent()
    r = a.handle("dragons " * 100)
    assert r.action == "reject_input" and r.data["code"] == "TOO_LONG"
    r = a.handle("!!! ??? ...")
    assert r.action == "reject_input" and r.data["code"] == "NO_TEXT"


def test_N03_retrieval_failure_is_handled_and_recoverable(make_agent, monkeypatch):
    a = make_agent()
    a.handle("I love mysteries")

    def boom(*args, **kwargs):
        raise RetrievalError("simulated FAISS failure")

    monkeypatch.setattr(a.index, "search", boom)
    r = a.handle("a murder in a foggy harbour town")
    assert r.action == "retrieval_error"
    assert "preferences" in r.text
    monkeypatch.undo()
    r = a.handle("a murder in a foggy harbour town")   # service back -> works, memory intact
    assert r.action == "recommend" and "B011" in r.data["results"]
    assert "Mystery" in a.store.profile("tester").liked_genres


def test_N04_corrupt_index_file_is_rebuilt(catalogue, real_index, tmp_path):
    idx = BookIndex(catalogue, real_index.encoder, tmp_path / "idx")
    assert idx.load_or_build() == "built"
    idx._faiss_path().write_bytes(b"not a faiss index")
    idx2 = BookIndex(catalogue, real_index.encoder, tmp_path / "idx")
    assert idx2.load_or_build() == "built"           # detected corruption, rebuilt
    assert idx2.search("python programming for beginners", 3)
    idx3 = BookIndex(catalogue, real_index.encoder, tmp_path / "idx")
    assert idx3.load_or_build() == "loaded"          # healthy index is reused


def test_N05_bad_references_to_results(make_agent):
    a = make_agent()
    r = a.handle("tell me about the second one")
    assert r.action == "details_error" and "haven't shown" in r.text
    a.handle("introduction to python programming for beginners")
    r = a.handle("tell me about #9")
    assert r.action == "details_error" and "no #9" in r.text
    r = a.handle("more")
    assert r.action in ("more", "more_exhausted")


def test_N06_out_of_scope_reservation(make_agent):
    a = make_agent()
    a.handle("introduction to python programming for beginners")
    before = list(a.state.last_results)
    r = a.handle("reserve the first one for me")
    assert r.action == "out_of_scope"
    assert "shelf" in r.text
    assert a.state.last_results == before


def test_N07_gibberish_gets_low_confidence_clarification(make_agent):
    a = make_agent()
    r = a.handle("xqzt blorf wibble")
    assert r.action == "clarify_low_confidence"


def test_N08_impossible_constraints_give_no_match(make_agent):
    a = make_agent()
    r = a.handle("a thriller by Rohan Desai published before 2010")
    assert r.action == "no_match"
    assert "Rohan Desai" in r.text and "2009" in r.text


def test_N09_forget_preferences(make_agent):
    a = make_agent()
    a.handle("I love fantasy")
    a.handle("tell me about something")  # harmless
    r = a.handle("forget my preferences")
    assert r.action == "forget"
    assert a.store.profile("tester").is_empty()
