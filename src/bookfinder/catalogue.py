"""Catalogue loading and validation (data layer for L6 retrieval)."""
from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

REQUIRED_COLUMNS = ["book_id", "title", "author", "genre", "year", "pages", "shelf", "copies", "description"]


@dataclass(frozen=True)
class Book:
    book_id: str
    title: str
    author: str
    genre: str
    year: int
    pages: int
    shelf: str
    copies: int
    description: str

    def index_text(self) -> str:
        """Text that is embedded into the vector index."""
        return f"{self.title}. {self.genre}. {self.description}"


class CatalogueError(ValueError):
    pass


class Catalogue:
    def __init__(self, books: list[Book]):
        if not books:
            raise CatalogueError("Catalogue is empty")
        self.books = books
        self.by_id = {b.book_id: b for b in books}
        if len(self.by_id) != len(books):
            raise CatalogueError("Duplicate book_id values in catalogue")
        self.genres = sorted({b.genre for b in books})
        self.authors = sorted({b.author for b in books})

    @classmethod
    def from_csv(cls, path: Path) -> "Catalogue":
        if not Path(path).exists():
            raise CatalogueError(f"Catalogue file not found: {path}")
        books: list[Book] = []
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise CatalogueError(f"Catalogue is missing columns: {missing}")
            for line_no, row in enumerate(reader, start=2):
                try:
                    books.append(Book(
                        book_id=row["book_id"].strip(),
                        title=row["title"].strip(),
                        author=row["author"].strip(),
                        genre=row["genre"].strip(),
                        year=int(row["year"]),
                        pages=int(row["pages"]),
                        shelf=row["shelf"].strip(),
                        copies=int(row["copies"]),
                        description=row["description"].strip(),
                    ))
                except (KeyError, ValueError) as exc:
                    raise CatalogueError(f"Bad catalogue row at line {line_no}: {exc}") from exc
        return cls(books)

    def fingerprint(self) -> str:
        """Hash of the indexed content; used to detect a stale FAISS index."""
        h = hashlib.sha256()
        for b in self.books:
            h.update(f"{b.book_id}|{b.index_text()}\n".encode())
        return h.hexdigest()[:16]

    def __len__(self) -> int:
        return len(self.books)
