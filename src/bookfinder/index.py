"""FAISS vector index over the catalogue (L6 semantic retrieval)."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import faiss
import numpy as np

from .catalogue import Book, Catalogue

log = logging.getLogger(__name__)


class RetrievalError(RuntimeError):
    pass


@dataclass
class Filters:
    """Hard constraints applied after vector search."""
    genres: set[str] = field(default_factory=set)
    authors: set[str] = field(default_factory=set)
    exclude_genres: set[str] = field(default_factory=set)
    exclude_authors: set[str] = field(default_factory=set)
    exclude_ids: set[str] = field(default_factory=set)
    min_year: int | None = None
    max_year: int | None = None
    min_pages: int | None = None
    max_pages: int | None = None

    def accepts(self, b: Book) -> bool:
        if self.genres and b.genre not in self.genres:
            return False
        if self.authors and b.author not in self.authors:
            return False
        if b.genre in self.exclude_genres or b.author in self.exclude_authors or b.book_id in self.exclude_ids:
            return False
        # year/pages == 0 means "unknown" (large imported catalogues); unknown values never satisfy a filter
        if (self.min_year is not None or self.max_year is not None) and b.year == 0:
            return False
        if (self.min_pages is not None or self.max_pages is not None) and b.pages == 0:
            return False
        if self.min_year is not None and b.year < self.min_year:
            return False
        if self.max_year is not None and b.year > self.max_year:
            return False
        if self.min_pages is not None and b.pages < self.min_pages:
            return False
        if self.max_pages is not None and b.pages > self.max_pages:
            return False
        return True

    def describe(self) -> str:
        parts = []
        if self.genres:
            parts.append("genre: " + ", ".join(sorted(self.genres)))
        if self.authors:
            parts.append("author: " + ", ".join(sorted(self.authors)))
        if self.exclude_genres:
            parts.append("excluding genre: " + ", ".join(sorted(self.exclude_genres)))
        if self.exclude_authors:
            parts.append("excluding author: " + ", ".join(sorted(self.exclude_authors)))
        if self.min_year:
            parts.append(f"from {self.min_year}")
        if self.max_year:
            parts.append(f"up to {self.max_year}")
        if self.min_pages:
            parts.append(f">= {self.min_pages} pages")
        if self.max_pages:
            parts.append(f"<= {self.max_pages} pages")
        return "; ".join(parts)

    def to_dict(self) -> dict:
        return {k: (sorted(v) if isinstance(v, set) else v) for k, v in self.__dict__.items()}


@dataclass
class Hit:
    book: Book
    score: float          # cosine similarity from FAISS
    boost: float = 0.0    # personalisation boost from memory (L5)
    reasons: list[str] = field(default_factory=list)
    weak: bool = False    # far below the best hit; shown but labelled

    @property
    def final(self) -> float:
        return self.score + self.boost


def mmr_select(hits: list[Hit], vectors, k: int, lam: float = 0.7) -> list[Hit]:
    """Maximal marginal relevance: re-order `hits` so the first `k` are relevant AND different from each other.

    The first pick is always the most relevant hit. Every later pick maximises
    `lam * relevance - (1 - lam) * (highest cosine similarity to the hits already picked)`.
    `lam` = 1 keeps the plain relevance order; smaller values favour variety. The hits after the first `k`
    follow in their original order, and ties are broken by original position, so the result is deterministic.
    `vectors` holds one embedding per hit (same order); rows are normalised here.
    """
    n = len(hits)
    if n == 0 or k <= 0:
        return list(hits)
    vecs = np.asarray(vectors, dtype="float32")
    if vecs.ndim != 2 or vecs.shape[0] != n:
        raise ValueError(f"expected {n} vectors, got shape {vecs.shape}")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vecs = vecs / norms
    sim = vecs @ vecs.T
    lam = min(max(float(lam), 0.0), 1.0)
    rel = [h.final for h in hits]
    chosen: list[int] = []
    rest = list(range(n))
    while rest and len(chosen) < min(k, n):
        if not chosen:
            best = max(rest, key=lambda i: (rel[i], -i))
        else:
            best = max(rest, key=lambda i: (lam * rel[i] - (1 - lam) * max(float(sim[i, j]) for j in chosen), -i))
        chosen.append(best)
        rest.remove(best)
    return [hits[i] for i in chosen] + [hits[i] for i in rest]


class BookIndex:
    def __init__(self, catalogue: Catalogue, encoder, index_dir: Path):
        self.catalogue = catalogue
        self.encoder = encoder
        self.index_dir = Path(index_dir)
        self.index: faiss.Index | None = None
        self.ids: list[str] = []

    # ---------- build / persist ----------
    def _meta_path(self) -> Path:
        return self.index_dir / f"meta_{self.encoder.name}.json"

    def _faiss_path(self) -> Path:
        return self.index_dir / f"books_{self.encoder.name}.faiss"

    def build(self) -> None:
        texts = [b.index_text() for b in self.catalogue.books]
        self.encoder.fit(texts)
        vecs = self.encoder.encode(texts)
        self.index = faiss.IndexFlatIP(vecs.shape[1])  # exact search; catalogue is small
        self.index.add(vecs)
        self.ids = [b.book_id for b in self.catalogue.books]
        self.index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self._faiss_path()))
        meta = {"fingerprint": self.catalogue.fingerprint(), "encoder": self.encoder.name,
                "model": getattr(self.encoder, "model_name", ""), "ids": self.ids,
                "encoder_state": self.encoder.state()}
        self._meta_path().write_text(json.dumps(meta))
        log.info("Built FAISS index with %d vectors (dim=%d)", len(self.ids), vecs.shape[1])

    def load_or_build(self, force: bool = False) -> str:
        """Returns 'loaded' or 'built'. Rebuilds if the index is missing, corrupt or stale."""
        if not force and self._faiss_path().exists() and self._meta_path().exists():
            try:
                meta = json.loads(self._meta_path().read_text())
                same_catalogue = meta.get("fingerprint") == self.catalogue.fingerprint()
                # The index file is named after the encoder type only, so a different model of the same type
                # (e.g. another 384-d sentence-transformer) would otherwise reuse the wrong vectors.
                same_model = meta.get("model", "") == getattr(self.encoder, "model_name", "")
                if same_catalogue and same_model:
                    self.index = faiss.read_index(str(self._faiss_path()))
                    self.ids = meta["ids"]
                    self.encoder.load_state(meta.get("encoder_state", {}))
                    return "loaded"
                log.info("Catalogue or embedding model changed; rebuilding index")
            except Exception as exc:
                log.warning("Index unreadable (%s); rebuilding", exc)
        self.build()
        return "built"

    # ---------- search ----------
    def search(self, query: str, k: int, filters: Filters | None = None) -> list[Hit]:
        if self.index is None:
            raise RetrievalError("Index not loaded")
        if not query.strip():
            raise RetrievalError("Empty query")
        filters = filters or Filters()
        try:
            qv = self.encoder.encode([query])
            # The catalogue is small, so score everything and filter afterwards; this
            # guarantees filters never starve the result list. (For a large catalogue
            # use an IDSelector or a larger candidate pool instead.)
            scores, idx = self.index.search(qv, self.index.ntotal)
        except Exception as exc:
            raise RetrievalError(f"Vector search failed: {exc}") from exc
        hits: list[Hit] = []
        for score, i in zip(scores[0], idx[0]):
            if i < 0:
                continue
            book = self.catalogue.by_id[self.ids[i]]
            if filters.accepts(book):
                hits.append(Hit(book=book, score=float(score)))
            if len(hits) >= k:
                break
        return hits
