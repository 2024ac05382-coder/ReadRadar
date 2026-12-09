"""Dialogue orchestrator: the goal/action loop (L1-L3) that ties together NLU, memory (L5)
and semantic retrieval (L6).

Per turn:  validate input -> parse (intent + slots) -> read memory -> decide action
           -> [retrieve -> personalise -> check confidence/ambiguity] -> validate output
           -> write memory -> respond -> log trace.
"""
from __future__ import annotations

import copy
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import responder
from .catalogue import Catalogue
from .config import Settings
from .index import BookIndex, Filters, Hit, RetrievalError, mmr_select
from .memory import PreferenceStore, Profile, SessionState
from .nlu import NLU, Parse, Slots
from .validation import validate_hits, validate_input


@dataclass
class Reply:
    text: str
    action: str
    data: dict = field(default_factory=dict)


class BookFinderAgent:
    def __init__(self, settings: Settings, catalogue: Catalogue, index: BookIndex,
                 store: PreferenceStore, user_id: str, log_path: Path | None = None):
        self.s = settings
        self.catalogue = catalogue
        self.index = index
        self.store = store
        self.user_id = user_id
        self.log_path = Path(log_path) if log_path else None
        self.last_trace: dict = {}      # trace record of the most recent turn (shown in the UI / --show-trace)
        self._build_nlu()
        self.new_session()

    def _build_nlu(self) -> None:
        self.nlu = NLU(self.catalogue.genres, self.catalogue.authors, [b.title for b in self.catalogue.books])
        self._nlu_version = getattr(self.catalogue, "version", 0)

    def new_session(self) -> None:
        """Short-term memory is reset; the long-term preference store is untouched."""
        self.session_id = uuid.uuid4().hex[:8]
        self.state = SessionState(self.user_id, self.s.history_turns)

    # ------------------------------------------------------------------ main loop
    def handle(self, text: str | None) -> Reply:
        t0 = time.perf_counter()
        self.state.turn += 1
        trace: dict = {"memory_reads": [], "memory_writes": [], "retrieval": None}
        parse: Parse | None = None
        check = validate_input(text, self.s.max_input_chars)
        if not check.ok:
            reply = Reply(check.error, "reject_input", {"code": check.code})
        else:
            self.state.add_turn("user", check.cleaned)
            if hasattr(self.index, "warm"):     # live API catalogue: learn authors/titles named in the text
                self.index.warm(check.cleaned)
                if getattr(self.catalogue, "version", 0) != self._nlu_version:
                    self._build_nlu()
            parse = self.nlu.parse(check.cleaned)
            try:
                reply = self._decide(parse, trace)
            except RetrievalError as exc:
                reply = Reply("Sorry - the catalogue search is unavailable right now, so I can't fetch books. "
                              "Your preferences and this conversation are kept; please try again in a moment.",
                              "retrieval_error", {"error": str(exc)})
            self.state.add_turn("bot", reply.text)
        latency = (time.perf_counter() - t0) * 1000
        reply.data["latency_ms"] = round(latency, 1)
        rec = self._record(text, parse, reply, trace, latency)
        self.last_trace = json.loads(json.dumps(rec, default=str))
        self._log(rec)
        return reply

    def _decide(self, p: Parse, trace: dict) -> Reply:
        if self.state.pending and p.intent != "unset_pref":
            r = self._resolve_pending(p, trace)
            if r is not None:
                return r
        intent = p.intent
        if intent == "quit":
            return Reply("Goodbye! Your reading preferences are saved for next time.", "quit")
        if intent == "help":
            return Reply(responder.HELP, "help")
        if intent == "greeting":
            prof = self._profile(trace)
            if not prof.is_empty():
                liked = prof.top_genres(2) + prof.top_authors(1)
                msg = "Welcome back! " + (f"Last time you told me you enjoy {', '.join(liked)}. " if liked else "")
                return Reply(msg + "What would you like to read today?", "greet")
            return Reply("Hello! I'm the library book finder. Describe the kind of book you're after "
                         "and I'll search the catalogue by meaning. Type 'help' for examples.", "greet")
        if intent == "forget":
            n = self.store.forget(self.user_id)
            trace["memory_writes"].append({"op": "forget", "rows": n})
            self.state.last_filters = None
            return Reply(f"Done - I've deleted your saved preferences ({n} item{'s' if n != 1 else ''}).", "forget")
        if intent == "show_prefs":
            return Reply(responder.profile_summary(self._profile(trace)), "show_prefs")
        if intent == "reserve":
            return self._reserve(p)
        if intent == "unset_pref":
            return self._unset_pref(p, trace)
        if intent == "set_pref":
            return self._set_pref(p, trace)
        if intent == "details":
            return self._details(p, trace)
        if intent == "more":
            return self._more(trace)
        if self.state.last_query and NLU.looks_like_refinement(p):
            return self._refine(p, trace)
        return self._search(p, trace)

    # ------------------------------------------------------------------ memory helpers
    def _profile(self, trace: dict) -> Profile:
        prof = self.store.profile(self.user_id)
        trace["memory_reads"].append(prof.to_dict())
        return prof

    def _personalise(self, hits: list[Hit], prof: Profile) -> list[Hit]:
        for h in hits:
            gw = prof.liked_genres.get(h.book.genre)
            if gw:
                h.boost += self.s.genre_boost * min(gw, 2.0) / 2.0
                h.reasons.append(f"you like {h.book.genre}")
            aw = prof.liked_authors.get(h.book.author)
            if aw:
                h.boost += self.s.author_boost * min(aw, 2.0) / 2.0
                h.reasons.append(f"you like {h.book.author}")
        return sorted(hits, key=lambda h: -h.final)

    # ------------------------------------------------------------------ intents
    def _set_pref(self, p: Parse, trace: dict) -> Reply:
        sl, w = p.slots, self.s.explicit_weight
        saved = []
        for g in sl.genres:
            self.store.set_explicit(self.user_id, "genre", g, 1, w); saved.append(f"you like {g}")
        for a in sl.authors:
            self.store.set_explicit(self.user_id, "author", a, 1, w); saved.append(f"you like {a}")
        for g in sl.exclude_genres:
            self.store.set_explicit(self.user_id, "genre", g, -1, w); saved.append(f"you'd rather avoid {g}")
        for a in sl.exclude_authors:
            self.store.set_explicit(self.user_id, "author", a, -1, w); saved.append(f"you'd rather avoid {a}")
        trace["memory_writes"].append({"op": "set_explicit", "items": saved})
        ack = "Got it - I'll remember that " + " and ".join(saved) + "."
        if p.has_request:
            r = self._search(p, trace, preface=ack)
            r.action = "set_pref+" + r.action
            return r
        return Reply(ack + " Ask me for a recommendation whenever you're ready.", "set_pref")

    def _unset_pref(self, p: Parse, trace: dict) -> Reply:
        """Withdraw individual stored preferences ("I don't mind horror anymore"); the rest stay."""
        sl = p.slots
        removed: list[str] = []
        missing: list[str] = []
        gone_genres: set[str] = set()
        gone_authors: set[str] = set()
        for g in sorted(sl.genres | sl.exclude_genres):
            if self.store.remove(self.user_id, "genre", g):
                removed.append(g)
                gone_genres.add(g)
            else:
                missing.append(g)
        for a in sorted(sl.authors | sl.exclude_authors):
            if self.store.remove(self.user_id, "author", a):
                removed.append(a)
                gone_authors.add(a)
            else:
                missing.append(a)
        trace["memory_writes"].append({"op": "remove", "items": removed, "not_stored": missing})
        # a dislike that was copied into the current conversation's filters must stop applying as well
        filter_sets = [self.state.last_filters]
        if self.state.pending and self.state.pending.get("filters") is not None:
            filter_sets.append(self.state.pending["filters"])
        for f in filter_sets:
            if f is not None:
                f.exclude_genres -= gone_genres
                f.exclude_authors -= gone_authors
        parts = []
        if removed:
            parts.append(f"Done - I've removed {', '.join(removed)} from what I remember about you.")
        if missing:
            parts.append(f"I didn't have anything saved for {', '.join(missing)}, so nothing changed there.")
        return Reply(" ".join(parts), "unset_pref", {"removed": removed, "not_stored": missing})

    def _search(self, p: Parse, trace: dict, preface: str = "", force: bool = False,
                ) -> Reply:
        sl = p.slots
        filters = Filters(genres=set(sl.genres), authors=set(sl.authors),
                          exclude_genres=set(sl.exclude_genres), exclude_authors=set(sl.exclude_authors),
                          min_year=sl.min_year, max_year=sl.max_year, min_pages=sl.min_pages,
                          max_pages=sl.max_pages)
        query = p.text
        if sl.exclude_genres or sl.exclude_authors:  # keep negated words out of the semantic query
            query = " ".join(p.content_tokens + sorted(sl.genres) + sorted(sl.authors)) or p.text
        vague = len(p.content_tokens) < 2 and not sl.genres and not sl.authors
        return self._run(query, filters, p.content_tokens, trace, preface=preface, force=force,
                         vague=vague and not force)

    def _run(self, query: str, filters: Filters, tokens: list[str], trace: dict, preface: str = "",
             force: bool = False, vague: bool = False) -> Reply:
        prof = self._profile(trace)
        explicit_g, explicit_a = set(filters.genres), set(filters.authors)
        mem_excl_g = prof.disliked_genres - explicit_g - filters.exclude_genres
        mem_excl_a = prof.disliked_authors - explicit_a - filters.exclude_authors
        filters.exclude_genres |= mem_excl_g
        filters.exclude_authors |= mem_excl_a
        conflicts = sorted((explicit_g & prof.disliked_genres) | (explicit_a & prof.disliked_authors))
        if conflicts:  # the current request wins over a stored dislike, but say so
            preface = (preface + " " if preface else "") + (
                f"Note: you told me you'd rather avoid {', '.join(conflicts)}, but you asked for it this time, "
                "so I've included it.")

        if vague:
            if prof.liked_genres or prof.liked_authors:
                if prof.liked_genres:
                    filters.genres = set(prof.top_genres(2))
                else:
                    filters.authors = set(prof.top_authors(2))
                used = prof.top_genres(2) or prof.top_authors(2)
                preface = (preface + " " if preface else "") + \
                    f"You didn't specify much, so I used your saved preferences ({', '.join(used)})."
                query = query + " " + " ".join(used)
                force = True  # the query is now built from memory; skip confidence/ambiguity checks
            else:
                self.state.pending = {"type": "need_topic", "filters": filters}
                return Reply((preface + " " if preface else "") + responder.clarify_topic(self.catalogue.genres),
                             "clarify_topic")

        window = max(self.s.top_k, self.s.ambiguity_window)
        if self.s.diversify:
            window = max(window, self.s.mmr_pool)   # a larger candidate pool for MMR
        hits = self.index.search(query, k=window, filters=filters)
        trace["retrieval"] = {"query": query, "filters": filters.to_dict(),
                              "raw_hits": [(h.book.book_id, round(h.score, 3)) for h in hits]}
        self.state.last_query, self.state.last_filters = query, filters
        if not hits:
            self.state.last_results = []
            return Reply(f"I couldn't find any book matching all of: {filters.describe()}. "
                         "Try relaxing one of those constraints.", "no_match", {"filters": filters.to_dict()})
        hits = self._personalise(hits, prof)
        enc = self.index.encoder
        if mem_excl_g or mem_excl_a:
            # transparency: tell the user when a remembered dislike hid better-scoring books
            probe_f = copy.deepcopy(filters)
            probe_f.exclude_genres -= mem_excl_g
            probe_f.exclude_authors -= mem_excl_a
            hidden = [h for h in self.index.search(query, k=window, filters=probe_f)
                      if (h.book.genre in mem_excl_g or h.book.author in mem_excl_a) and h.score > hits[0].score]
            if hidden:
                what = ", ".join(sorted(mem_excl_g | mem_excl_a))
                preface = (preface + " " if preface else "") + (
                    f"I skipped {len(hidden)} better-matching book{'s' if len(hidden) > 1 else ''} because you "
                    f"told me you'd rather avoid {what} (ask for it by name to include it).")
                trace.setdefault("memory_effects", []).append({"hidden_by_dislike": [h.book.book_id for h in hidden]})

        if not force and enc.is_low_confidence(query, hits[0].score):
            self.state.pending = {"type": "rephrase"}
            return Reply(responder.clarify_low_confidence(hits), "clarify_low_confidence",
                         {"top_score": round(hits[0].score, 3)})

        if not force and not filters.genres and not filters.authors:
            # ambiguous = several near-tied hits (within `ambiguity_spread` of the best) from different genres
            best = hits[0].score
            near = [h for h in hits[: self.s.ambiguity_window] if best - h.score <= enc.ambiguity_spread]
            genres: list[str] = []
            for h in near:
                if h.book.genre not in genres:
                    genres.append(h.book.genre)
            spread = best - near[-1].score
            if len(genres) >= self.s.ambiguity_min_genres:
                liked = [g for g in genres if g in prof.liked_genres]
                if liked:  # memory resolves the ambiguity without asking
                    filters.genres = {liked[0]}
                    preface = (preface + " " if preface else "") + \
                        f"That could match several genres; I went with {liked[0]} because you told me you like it."
                    return self._run(query, filters, tokens, trace, preface=preface, force=True)
                options = genres[:3]
                self.state.pending = {"type": "genre_choice", "options": options, "query": query,
                                      "filters": filters, "tokens": tokens}
                return Reply((preface + " " if preface else "") + responder.clarify_genre(options),
                             "clarify_genre", {"options": options, "spread": round(spread, 3)})
        return self._answer(hits, tokens, prof, trace, preface)

    def _diversify(self, hits: list[Hit], trace: dict) -> list[Hit]:
        """Optional MMR re-ordering of the candidate pool (settings.diversify). Never changes which books are
        eligible, only the order, and falls back to the plain order if anything goes wrong."""
        if not self.s.diversify or len(hits) <= self.s.top_k:
            return hits
        # Plain MMR would happily promote an irrelevant book just because it is unlike the others, so only
        # candidates that are reasonably relevant (>= mmr_min_ratio of the best score) take part.
        floor = self.s.mmr_min_ratio * max(h.final for h in hits)
        pool = [h for h in hits if h.final >= floor]
        if len(pool) <= self.s.top_k:
            return hits
        rest = [h for h in hits if h.final < floor]
        try:
            vecs = self.index.encoder.encode([h.book.index_text() for h in pool])
            ordered = mmr_select(pool, vecs, self.s.top_k, self.s.mmr_lambda) + rest
        except Exception as exc:  # keep answering with the relevance order
            trace["diversify_error"] = str(exc)
            return hits
        before = [h.book.book_id for h in hits[: self.s.top_k]]
        after = [h.book.book_id for h in ordered[: self.s.top_k]]
        if before != after:
            for h in ordered[: self.s.top_k]:
                if h.book.book_id not in before:
                    h.reasons.append("adds variety to the list")
            trace["diversified"] = {"lambda": self.s.mmr_lambda, "before": before, "after": after}
        return ordered

    def _answer(self, hits: list[Hit], tokens: list[str], prof: Profile, trace: dict, preface: str,
                action: str = "recommend") -> Reply:
        hits = self._diversify(hits, trace)
        f = self.state.last_filters
        if not (f and (f.genres or f.authors)) and hits:
            # with no hard genre/author filter, label hits far below the best one as weak
            floor = max(self.index.encoder.low_confidence, 0.5 * hits[0].score)
            for h in hits:
                h.weak = h.score < floor
        final, problems = validate_hits(hits, self.catalogue, self.s.top_k,
                                        self.state.last_filters.exclude_genres if self.state.last_filters else set(),
                                        self.state.last_filters.exclude_authors if self.state.last_filters else set())
        if problems:
            trace["output_validation"] = problems
        self.state.pending = None
        self.state.last_results = [h.book.book_id for h in final]
        self.state.shown_ids |= set(self.state.last_results)
        if trace.get("retrieval") is not None:
            trace["retrieval"]["final"] = [(h.book.book_id, round(h.score, 3), round(h.boost, 3), h.weak)
                                           for h in final]
        rows = [{"book_id": h.book.book_id, "title": h.book.title, "author": h.book.author, "genre": h.book.genre,
                 "year": h.book.year, "pages": h.book.pages, "score": round(h.score, 3), "boost": round(h.boost, 3),
                 "final": round(h.final, 3), "weak": h.weak, "reasons": responder.explain(h, tokens)} for h in final]
        return Reply(responder.results(final, tokens, preface), action,
                     {"results": self.state.last_results, "hits": rows})

    def _refine(self, p: Parse, trace: dict) -> Reply:
        sl = p.slots
        f = copy.deepcopy(self.state.last_filters) if self.state.last_filters else Filters()
        f.exclude_ids = set()
        if sl.genres:
            f.genres = set(sl.genres)
            f.exclude_genres -= f.genres  # asking for a genre by name overrides an inherited/remembered exclusion
        if sl.authors:
            f.authors = set(sl.authors)
            f.exclude_authors -= f.authors
        f.exclude_genres |= sl.exclude_genres
        f.exclude_authors |= sl.exclude_authors
        f.genres -= sl.exclude_genres
        f.authors -= sl.exclude_authors
        for attr in ("min_year", "max_year", "min_pages", "max_pages"):
            if getattr(sl, attr) is not None:
                setattr(f, attr, getattr(sl, attr))
        query = self.state.last_query or p.text
        if p.content_tokens:
            query = f"{query} {' '.join(p.content_tokens)}"
        preface = f"Refining your previous search ({f.describe() or 'same topic'})."
        r = self._run(query, f, p.content_tokens or query.split(), trace, preface=preface, force=True)
        if r.action == "recommend":
            r.action = "refine"
        return r

    def _more(self, trace: dict) -> Reply:
        if not self.state.last_query:
            return Reply("There's no earlier search to continue yet - what would you like to read?", "more_nothing")
        f = copy.deepcopy(self.state.last_filters) or Filters()
        f.exclude_ids = set(self.state.shown_ids)
        saved = (self.state.last_query, self.state.last_filters, list(self.state.last_results))
        r = self._run(self.state.last_query, f, self.state.last_query.split(), trace,
                      preface="More options for your last request (skipping ones already shown).", force=True)
        if r.action == "no_match":
            self.state.last_query, self.state.last_filters, self.state.last_results = saved
            return Reply("That's every book in the catalogue matching your last request. "
                         "Try a new description or relax a filter.", "more_exhausted")
        r.action = "more"
        return r

    def _pick(self, p: Parse) -> tuple[str | None, str | None]:
        """Resolve which book the user means. Returns (book_id, error_message)."""
        if p.slots.title:
            return next(b.book_id for b in self.catalogue.books if b.title == p.slots.title), None
        res = self.state.last_results
        if not res:
            return None, "I haven't shown you any books yet - tell me what you'd like to read first."
        if p.slots.ordinal is None:
            if len(res) == 1:
                return res[0], None
            return None, f"Which one do you mean? Say a number from 1 to {len(res)}."
        i = p.slots.ordinal
        if i == -1:
            return res[-1], None
        if not 0 <= i < len(res):
            return None, f"There's no #{i + 1} in the last list - please choose 1 to {len(res)}."
        return res[i], None

    def _details(self, p: Parse, trace: dict) -> Reply:
        bid, err = self._pick(p)
        if err:
            return Reply(err, "details_error")
        book = self.catalogue.by_id[bid]
        remembered = []
        for kind, value in (("genre", book.genre), ("author", book.author)):
            if self.store.add_implicit(self.user_id, kind, value, self.s.implicit_weight):
                remembered.append(value)
        trace["memory_writes"].append({"op": "add_implicit", "book": bid, "items": remembered})
        return Reply(responder.details(book, remembered), "details", {"book": bid})

    def _reserve(self, p: Parse) -> Reply:
        bid, _ = self._pick(p)
        where = ""
        if bid:
            b = self.catalogue.by_id[bid]
            where = f" '{b.title}' is on shelf {b.shelf} ({b.copies} cop{'y' if b.copies == 1 else 'ies'})."
        return Reply("Reservations aren't supported in this version - I can only search the catalogue and "
                     "remember your preferences. Please reserve at the issue desk or library portal." + where,
                     "out_of_scope")

    def _resolve_pending(self, p: Parse, trace: dict) -> Reply | None:
        pend = self.state.pending
        if pend["type"] == "genre_choice":
            options = pend["options"]
            choice = None
            if p.slots.genres:
                choice = sorted(p.slots.genres)[0]
            elif p.slots.ordinal is not None and 0 <= p.slots.ordinal < len(options):
                choice = options[p.slots.ordinal]
            elif p.is_any_answer:
                choice = "ANY"
            if choice:
                self.state.pending = None
                f = copy.deepcopy(pend["filters"])
                pre = "Showing a mix of genres." if choice == "ANY" else f"Great - {choice} it is."
                if choice != "ANY":
                    f.genres = {choice}
                    f.exclude_genres -= f.genres  # naming a genre overrides a remembered dislike (stored in the pending filters)
                return self._run(pend["query"], f, pend["tokens"], trace, preface=pre, force=True)
            if p.intent != "search" or len(p.content_tokens) >= 2:
                self.state.pending = None   # user moved on; treat as a new request
                return None
            return Reply(f"Sorry, I didn't catch that - reply with 1-{len(options)}, a genre name, or 'any'.",
                         "clarify_repeat")
        if pend["type"] == "need_topic":
            self.state.pending = None
            if p.intent != "search":
                return None
            if p.is_any_answer and not p.slots.has_constraints():
                return self._run("a popular well-loved engaging book", Filters(), [], trace,
                                 preface="Here's a varied selection to get you started.", force=True)
            return self._search(p, trace, force=True)
        self.state.pending = None  # "rephrase": just treat the new message normally
        return None

    # ------------------------------------------------------------------ logging
    def _record(self, text, parse: Parse | None, reply: Reply, trace: dict, latency: float) -> dict:
        """One JSON-friendly record per turn: used for the JSONL log, `last_trace` and the UI trace panel."""
        return {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": self.session_id, "user": self.user_id,
            "turn": self.state.turn, "input": text, "encoder": self.index.encoder.name,
            "intent": parse.intent if parse else None,
            "slots": parse.slots.to_dict() if parse else None,
            "content_tokens": parse.content_tokens if parse else None,
            "action": reply.action, "retrieval": trace.get("retrieval"),
            "memory_reads": trace.get("memory_reads"), "memory_writes": trace.get("memory_writes"),
            "output_validation": trace.get("output_validation"), "diversified": trace.get("diversified"),
            "state_after": _jsonable(self.state.snapshot()), "latency_ms": round(latency, 1),
            "response": reply.text,
        }

    def _log(self, rec: dict) -> None:
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")


def _jsonable(obj):
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, set):
        return sorted(obj)
    if isinstance(obj, Filters):
        return obj.to_dict()
    return obj
