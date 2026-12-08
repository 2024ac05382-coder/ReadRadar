"""Live catalogue: books are fetched from the Hugging Face datasets-server search API at query time
(dataset Eitanli/goodreads, ~10,000 books). Nothing is stored on disk: fetched books live in memory
for the session, and ranking is done by the same encoder (cosine similarity) used elsewhere.

Flow per query: keywords -> API full-text search (<=100 candidates) -> embed candidates -> cosine rank
-> metadata filters. The API does keyword recall; the embedding model does the semantic ranking.
"""
from __future__ import annotations

import ast
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

from .catalogue import Book, Catalogue
from .embedder import REQUEST_WORDS
from .index import Filters, Hit, RetrievalError

log = logging.getLogger(__name__)

API_URL = "https://datasets-server.huggingface.co/search"
DATASET = "Eitanli/goodreads"

# (our genre, Goodreads tags that map to it) - first match wins, most specific first.
GENRE_MAP = [
    ("Children's", {"Childrens", "Picture Books", "Middle Grade", "Kids"}),
    ("Horror", {"Horror"}),
    ("Science Fiction", {"Science Fiction", "Science Fiction Fantasy", "Dystopia", "Space"}),
    ("Fantasy", {"Fantasy", "High Fantasy", "Urban Fantasy", "Magic", "Epic Fantasy"}),
    ("Mystery", {"Mystery", "Crime", "Detective", "Cozy Mystery"}),
    ("Thriller", {"Thriller", "Suspense", "Mystery Thriller"}),
    ("Romance", {"Romance", "Contemporary Romance", "Historical Romance", "Chick Lit"}),
    ("Historical Fiction", {"Historical Fiction", "Historical"}),
    ("Biography", {"Biography", "Memoir", "Autobiography", "Biography Memoir"}),
    ("Self-Help", {"Self Help", "Personal Development", "Inspirational"}),
    ("Technology", {"Technology", "Computer Science", "Programming"}),
    ("Popular Science", {"Science", "Popular Science", "Nature", "Mathematics"}),
]
FALLBACK_GENRES = ["Classics", "Philosophy", "Psychology", "History", "Religion", "Poetry", "Humor",
                   "Business", "Politics", "Fiction", "Nonfiction"]
BASE_GENRES = [g for g, _ in GENRE_MAP]

_STOP = {"a", "an", "the", "of", "on", "in", "at", "to", "for", "and", "or", "with", "about", "is", "are", "i",
         "me", "my", "it", "that", "this", "some", "any", "by", "from", "be", "as", "but", "not", "no", "give",
         "have", "has", "would", "could", "can", "do", "does", "set", "where", "who", "what", "which"} | REQUEST_WORDS


def map_genre(tags: list[str]) -> str | None:
    tagset = set(tags)
    for genre, names in GENRE_MAP:
        if tagset & names:
            return genre
    for g in FALLBACK_GENRES:
        if g in tagset:
            return g
    return None


def _clean(text: str, limit: int = 700) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:end + 1] if end > 200 else cut.rsplit(" ", 1)[0] + "..."


def row_to_book(row_idx: int, row: dict) -> Book | None:
    try:
        tags = ast.literal_eval(row.get("Genres") or "[]")
    except (ValueError, SyntaxError):
        tags = []
    genre = map_genre(tags)
    title, author, desc = (row.get("Book") or "").strip(), (row.get("Author") or "").strip(), _clean(row.get("Description"))
    if not (genre and title and author and len(desc) >= 40):
        return None
    # year/pages are not in this dataset: 0 means "unknown"; shelf/copies are placeholders.
    return Book(f"G{row_idx:05d}", title, author, genre, 0, 0, f"{genre[:3].upper()}-{row_idx:05d}", 1, desc)


class ApiCatalogue(Catalogue):
    """Growing in-memory cache of books fetched from the API (never written to disk)."""

    def __init__(self):
        self.books: list[Book] = []
        self.by_id: dict[str, Book] = {}
        self.version = 0
        self._genres = set(BASE_GENRES)
        self._keys: dict[tuple[str, str], str] = {}   # (title, author) -> book_id; the dataset has duplicates

    def add(self, books: list[Book]) -> list[Book]:
        """Cache books; returns the canonical, de-duplicated books in the same order."""
        out: list[Book] = []
        for b in books:
            key = (b.title.lower(), b.author.lower())
            if key in self._keys:
                b = self.by_id[self._keys[key]]
            else:
                self._keys[key] = b.book_id
                self.books.append(b)
                self.by_id[b.book_id] = b
                self._genres.add(b.genre)
                self.version += 1
            if b not in out:
                out.append(b)
        return out

    @property
    def genres(self) -> list[str]:
        return sorted(self._genres)

    @property
    def authors(self) -> list[str]:
        return sorted({b.author for b in self.books})

    def fingerprint(self) -> str:
        return f"api-{self.version}"

    def __len__(self) -> int:
        return len(self.books)


def fetch_books(query: str, length: int = 100, retries: int = 2) -> list[Book]:
    params = urllib.parse.urlencode({"dataset": DATASET, "config": "default", "split": "train",
                                     "query": query, "offset": 0, "length": length})
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(f"{API_URL}?{params}", headers={"User-Agent": "bookfinder"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.load(resp)
            books = [b for r in data.get("rows", []) if (b := row_to_book(r["row_idx"], r["row"]))]
            return books
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            last = exc
            time.sleep(0.5 * (attempt + 1))
    raise RetrievalError(f"Book API request failed: {last}")


def keywords(text: str) -> str:
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", text) if w.lower() not in _STOP]
    return " ".join(words[:12])


class ApiIndex:
    """Drop-in replacement for BookIndex that retrieves candidates from the API on each query."""

    def __init__(self, catalogue: ApiCatalogue, encoder):
        self.catalogue = catalogue
        self.encoder = encoder
        self._vecs: dict[str, np.ndarray] = {}
        self._queries: dict[str, list[str]] = {}   # normalised API query -> candidate ids (session cache)
        # The offline spaCy encoder must be re-fitted on the candidate set; pretrained ones are cached.
        self._cacheable = getattr(encoder, "name", "") != "spacy-md"

    def load_or_build(self, force: bool = False) -> str:
        return "api"

    def _candidates(self, api_query: str) -> list[Book]:
        key = api_query.lower()
        if key not in self._queries:
            books = self.catalogue.add(fetch_books(api_query))
            self._queries[key] = [b.book_id for b in books]
        return [self.catalogue.by_id[i] for i in self._queries[key]]

    def warm(self, text: str) -> None:
        """Prefetch books mentioned in the user's text so the NLU can recognise their authors/titles."""
        kw = keywords(text)
        if kw:
            try:
                self._candidates(kw)
            except RetrievalError:
                pass

    def search(self, query: str, k: int, filters: Filters | None = None) -> list[Hit]:
        if not query.strip():
            raise RetrievalError("Empty query")
        filters = filters or Filters()
        terms = [keywords(query)] + sorted(filters.genres) + sorted(filters.authors)
        api_query = " ".join(t for t in terms if t).strip() or query
        cands = [b for b in self._candidates(api_query) if filters.accepts(b)]
        if not cands:
            return []
        try:
            if self._cacheable:
                missing = [b for b in cands if b.book_id not in self._vecs]
                if missing:
                    for b, v in zip(missing, self.encoder.encode([b.index_text() for b in missing])):
                        self._vecs[b.book_id] = v
                doc = np.vstack([self._vecs[b.book_id] for b in cands])
            else:
                texts = [b.index_text() for b in cands]
                self.encoder.fit(texts)
                doc = self.encoder.encode(texts)
            qv = self.encoder.encode([query])[0]
            scores = doc @ qv
        except Exception as exc:
            raise RetrievalError(f"Semantic ranking failed: {exc}") from exc
        order = np.argsort(-scores)[:k]
        return [Hit(book=cands[i], score=float(scores[i])) for i in order]
