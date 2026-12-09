"""Input preprocessing, intent detection and slot extraction (L1-L3).

Deterministic rules are used on purpose: the intents of a library finder are few and
well defined, rules are transparent to test, cost nothing and add ~1 ms latency.
Meaning-based matching of the request itself is left to the semantic retriever (L6).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

STOPWORDS = {
    "a", "an", "the", "to", "for", "of", "and", "or", "with", "about", "on", "in", "is", "it", "that", "this",
    "my", "me", "i", "you", "your", "we", "be", "am", "are", "was", "were", "some", "any", "one", "can", "could",
    "would", "should", "please", "what", "which", "who", "where", "how", "do", "does", "did", "there", "their",
    "by", "from", "at", "as", "so", "very", "really", "just", "also", "too", "but", "not", "no", "something",
    "anything", "everything", "get", "got", "have", "has", "like", "want", "need", "looking", "look", "find",
    "show", "give", "tell", "recommend", "suggest", "suggestion", "recommendation", "book", "books", "novel",
    "novels", "read", "reading", "good", "nice", "great", "best", "interesting", "story", "stories", "title",
    "titles", "kind", "sort", "type", "maybe", "now", "then", "other", "others", "again", "today", "tonight",
    "next", "weekend", "let", "lets", "let's", "hi", "hello", "hey", "thanks", "thank", "ok", "okay", "yes",
}

GENRE_ALIASES = {
    "science fiction": "Science Fiction", "sci-fi": "Science Fiction", "sci fi": "Science Fiction",
    "scifi": "Science Fiction", "science fictions": "Science Fiction", "sci-fis": "Science Fiction",
    "scifis": "Science Fiction",
    "fantasy": "Fantasy", "fantasies": "Fantasy",
    "mystery": "Mystery", "mysteries": "Mystery", "whodunit": "Mystery", "whodunnit": "Mystery",
    "crime fiction": "Mystery", "detective fiction": "Mystery",
    "thriller": "Thriller", "thrillers": "Thriller", "suspense": "Thriller",
    "romance": "Romance", "romances": "Romance", "romantic": "Romance", "love story": "Romance", "love stories": "Romance",
    "historical fiction": "Historical Fiction", "historical": "Historical Fiction",
    "horror": "Horror", "horrors": "Horror", "scary": "Horror",
    "popular science": "Popular Science", "pop science": "Popular Science", "science books": "Popular Science",
    "self-help": "Self-Help", "self help": "Self-Help", "personal development": "Self-Help",
    "biography": "Biography", "biographies": "Biography", "memoir": "Biography", "memoirs": "Biography",
    "autobiography": "Biography",
    "technology": "Technology", "tech": "Technology", "programming": "Technology", "coding": "Technology",
    "computer science": "Technology",
    "children's": "Children's", "childrens": "Children's", "children": "Children's", "kids": "Children's",
    "picture book": "Children's", "bedtime story": "Children's",
}

NEGATION = re.compile(r"(?:\bnot|\bno|\bwithout|\bexcept|\bexcluding|\bavoid|\bhate|\bdislike|"
                      r"\bdon'?t (?:really )?(?:like|want|enjoy)|\bdo not (?:like|want|enjoy)|\bnothing)"
                      r"\s+(?:\w+\s+){0,2}$")

ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3,
            "fifth": 4, "5th": 4, "last": -1}

INTENT_PATTERNS = [
    ("quit", re.compile(r"^(quit|exit|bye|goodbye)\b")),
    ("help", re.compile(r"^(help|\?)$|what can you do|how do (i|you) use")),
    ("forget", re.compile(r"\b(forget|clear|reset|delete|erase)\b.*\b(preferences?|everything|me|profile|memory)\b")),
    ("show_prefs", re.compile(r"what do you (know|remember)|\bmy (preferences|profile)\b|"
                              r"what (genres?|authors?) do i (like|prefer)")),
    ("reserve", re.compile(r"\b(reserve|borrow|place a hold|put on hold|check ?out|issue (it|this|that|the))\b")),
    ("details", re.compile(r"\b(tell me (more )?about|more (about|on|details)|details?( (of|on|for|about))?|"
                           r"describe|what is .+ about|what's .+ about)\b")),
    ("more", re.compile(r"^(show |any |give me |got any )?(more|others|other ones|something else|next)\b"
                        r"( please| ones| options| results| like (these|those|that))?[.!? ]*$")),
    ("greeting", re.compile(r"^(hi|hello|hey|namaste|good (morning|afternoon|evening))\b[!. ]*(there)?[!. ]*$")),
]

PREF_CUE = re.compile(r"\b(i (really |also )?(like|love|enjoy|prefer|adore)|my favou?rite (genre|author|writer)s? (is|are)|"
                      r"i'?m (a )?(big |huge )?fan of|i (really )?(don'?t|do not) (like|enjoy)|i (hate|dislike|can'?t stand))\b")
# Withdrawing ONE stored preference (as opposed to "forget my preferences", which clears all of them).
# Kept to unambiguous phrasings so that ordinary requests such as "I don't mind a short mystery" still search.
UNSET_CUE = re.compile(r"\b(?:i |we )?no longer (?:mind|avoid|dislike|hate|like|love|enjoy)\b|"
                       r"\b(?:don'?t|do not) (?:mind|dislike|hate|avoid)\b.*\b(?:any ?more|any longer)\b|"
                       r"\bstop avoiding\b|"
                       r"\bforget (?:that )?i (?:like|love|dislike|hate|don'?t like|do not like)\b|"
                       r"\bforget my (?:love|liking|dislike|hatred|preferences?|favou?rites?) (?:of|for|about|on)\b|"
                       r"\bremove\b.{0,40}\bfrom my (?:preferences|profile|likes|dislikes)\b")
REQUEST_CUE = re.compile(r"\b(suggest|recommend|find|show|give|looking for|want|need|search)\b")
REFINE_CUE = re.compile(r"^(only|just|but|and|now|what about|how about|instead|without|not|exclude|no |"
                        r"older|newer|shorter|longer|more recent|any by|anything by|by |in |from |published)")
ANY_CUE = re.compile(r"^(any|either|all|whatever|doesn'?t matter|no preference|none|surprise me|all of them)\b")


@dataclass
class Slots:
    genres: set[str] = field(default_factory=set)
    authors: set[str] = field(default_factory=set)
    exclude_genres: set[str] = field(default_factory=set)
    exclude_authors: set[str] = field(default_factory=set)
    min_year: int | None = None
    max_year: int | None = None
    min_pages: int | None = None
    max_pages: int | None = None
    ordinal: int | None = None
    title: str | None = None

    def has_constraints(self) -> bool:
        return bool(self.genres or self.authors or self.exclude_genres or self.exclude_authors
                    or self.min_year or self.max_year or self.min_pages or self.max_pages)

    def to_dict(self) -> dict:
        return {k: (sorted(v) if isinstance(v, set) else v) for k, v in self.__dict__.items()
                if v not in (None, set())}


@dataclass
class Parse:
    raw: str
    text: str                 # normalised lower-case text
    intent: str
    slots: Slots
    content_tokens: list[str]  # meaningful words left after removing stopwords and slot words
    is_pref_statement: bool = False
    has_request: bool = False
    is_any_answer: bool = False


def normalise(text: str) -> str:
    text = text.replace("’", "'").strip().lower()
    return re.sub(r"\s+", " ", text)


class NLU:
    def __init__(self, genres: list[str], authors: list[str], titles: list[str]):
        self.genres = genres
        self.authors = authors
        self.titles = titles
        self.alias_items = sorted(GENRE_ALIASES.items(), key=lambda kv: -len(kv[0]))  # longest first
        for g in genres:  # make sure every catalogue genre is reachable by its own name
            self.alias_items.append((g.lower(), g))
        self.full_names = {a.lower(): a for a in authors}
        surnames: dict[str, list[str]] = {}
        for a in authors:
            surnames.setdefault(a.split()[-1].lower(), []).append(a)
        self.surnames = {s: v[0] for s, v in surnames.items() if len(v) == 1}  # unique surnames only

    # ---------- slot extraction ----------
    @staticmethod
    def _negated(text: str, start: int) -> bool:
        return bool(NEGATION.search(text[max(0, start - 30):start]))

    def _genres(self, text: str, slots: Slots, consumed: list[tuple[int, int]]) -> None:
        for alias, genre in self.alias_items:
            for m in re.finditer(rf"(?<![\w-]){re.escape(alias)}(?![\w-])", text):
                if any(s <= m.start() < e for s, e in consumed):
                    continue
                consumed.append((m.start(), m.end()))
                (slots.exclude_genres if self._negated(text, m.start()) else slots.genres).add(genre)

    def _authors(self, text: str, slots: Slots, consumed: list[tuple[int, int]]) -> None:
        found: list[tuple[int, int, str]] = []
        for name_l, name in self.full_names.items():
            for m in re.finditer(rf"\b{re.escape(name_l)}\b", text):
                found.append((m.start(), m.end(), name))
        if not found:  # surname-only or misspelt names
            for m in re.finditer(r"[a-z][a-z'-]{3,}", text):
                tok = m.group(0)
                if tok in self.surnames:
                    found.append((m.start(), m.end(), self.surnames[tok]))
                    continue
                if len(tok) >= 6:
                    close = difflib.get_close_matches(tok, list(self.surnames), n=1, cutoff=0.85)
                    if close:
                        found.append((m.start(), m.end(), self.surnames[close[0]]))
        for s, e, name in found:
            if any(cs <= s < ce for cs, ce in consumed):
                continue
            consumed.append((s, e))
            (slots.exclude_authors if self._negated(text, s) else slots.authors).add(name)

    @staticmethod
    def _numbers(text: str, slots: Slots) -> None:
        if m := re.search(r"\b(after|since|from|newer than)\s+((?:19|20)\d\d)\b", text):
            year = int(m.group(2))
            slots.min_year = year + 1 if m.group(1) in ("after", "newer than") else year
        if m := re.search(r"\b(before|until|prior to|older than)\s+((?:19|20)\d\d)\b", text):
            year = int(m.group(2))
            slots.max_year = year - 1 if m.group(1) in ("before", "prior to", "older than") else year
        if m := re.search(r"\b(?:published )?in ((?:19|20)\d\d)\b", text):
            slots.min_year = slots.max_year = int(m.group(1))
        if slots.min_year is None and re.search(r"\b(recent|latest|new releases?|newer|newest|more recent)\b", text):
            slots.min_year = 2021
        if m := re.search(r"\b(?:under|less than|below|fewer than)\s+(\d{2,4})\s+pages\b", text):
            slots.max_pages = int(m.group(1))
        elif re.search(r"\b(short|shorter|quick read|light read)\b", text):
            slots.max_pages = 300
        if m := re.search(r"\b(?:over|more than|above|at least)\s+(\d{2,4})\s+pages\b", text):
            slots.min_pages = int(m.group(1))
        elif re.search(r"\b(long|longer|epic|chunky)\b", text):
            slots.min_pages = 400

    @staticmethod
    def _ordinal(text: str, slots: Slots) -> None:
        for word, pos in ORDINALS.items():
            if re.search(rf"\b{word}\b", text):
                slots.ordinal = pos
                return
        if m := re.search(r"(?:#|\bnumber\s*|\bno\.?\s*|\boption\s*|\bbook\s*|^)(\d{1,2})\b", text):
            slots.ordinal = int(m.group(1)) - 1

    def _title(self, text: str, slots: Slots) -> None:
        for t in sorted(self.titles, key=len, reverse=True):
            if t.lower() in text:
                slots.title = t
                return

    # ---------- main entry ----------
    def parse(self, raw: str) -> Parse:
        text = normalise(raw)
        slots = Slots()
        consumed: list[tuple[int, int]] = []
        self._title(text, slots)
        title_free = text.replace(slots.title.lower(), " ") if slots.title else text
        self._genres(title_free, slots, consumed)
        self._authors(title_free, slots, consumed)
        self._numbers(title_free, slots)
        self._ordinal(title_free, slots)

        intent = "search"
        for name, pat in INTENT_PATTERNS:
            if pat.search(text):
                intent = name
                break

        # content words = what is left for semantic search after removing slot words and stopwords
        leftover = title_free
        for s, e in sorted(consumed, reverse=True):
            leftover = leftover[:s] + " " + leftover[e:]
        leftover = re.sub(r"\b(19|20)\d\d\b|\d+", " ", leftover)
        tokens = [t for t in re.findall(r"[a-z][a-z'-]+", leftover)
                  if t not in STOPWORDS and t not in ORDINALS and len(t) > 2]
        tokens = [t for t in tokens if t not in {
            "genre", "genres", "author", "authors", "writer", "writers", "favourite", "favorite", "fan", "love",
            "enjoy", "prefer", "hate", "dislike", "don't", "only", "published", "pages", "page", "after",
            "before", "since", "recent", "latest", "newer", "older", "short", "shorter", "long", "longer",
            "more", "less", "ones", "please", "instead", "without", "except", "excluding", "avoid"}]

        is_pref = bool(PREF_CUE.search(text)) and bool(
            slots.genres or slots.authors or slots.exclude_genres or slots.exclude_authors)
        if intent == "search" and is_pref:
            intent = "set_pref"
        targets = slots.genres | slots.exclude_genres | slots.authors | slots.exclude_authors
        if intent in ("search", "set_pref", "forget") and targets and UNSET_CUE.search(text):
            intent = "unset_pref"      # "I don't mind horror anymore", "forget my love of romance"
        return Parse(raw=raw, text=text, intent=intent, slots=slots, content_tokens=tokens,
                     is_pref_statement=is_pref, has_request=bool(REQUEST_CUE.search(text)),
                     is_any_answer=bool(ANY_CUE.search(text)))

    @staticmethod
    def looks_like_refinement(p: Parse) -> bool:
        return bool(REFINE_CUE.search(p.text)) or (p.slots.has_constraints() and not p.content_tokens)
