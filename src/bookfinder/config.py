"""Central configuration. Every value can be overridden with an environment variable (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass
class Settings:
    # None => live book API (default, nothing stored). A CSV path => offline mode (used by tests/evidence).
    catalogue_path: Path | None = field(default_factory=lambda: Path(os.environ["BF_CATALOGUE"]) if os.getenv("BF_CATALOGUE") else None)
    index_dir: Path = field(default_factory=lambda: Path(_env("BF_INDEX_DIR", str(ROOT / "index"))))
    memory_db: Path = field(default_factory=lambda: Path(_env("BF_MEMORY_DB", str(ROOT / "data" / "memory.sqlite"))))
    log_path: Path = field(default_factory=lambda: Path(_env("BF_LOG", str(ROOT / "logs" / "conversation.jsonl"))))

    # Encoder: "auto" tries sentence-transformers MiniLM first, then the offline spaCy fallback.
    encoder: str = field(default_factory=lambda: _env("BF_ENCODER", "auto"))
    model_name: str = field(default_factory=lambda: _env("BF_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))

    top_k: int = 3                 # books shown per answer
    ambiguity_window: int = 5      # top-N hits inspected for genre ambiguity
    ambiguity_min_genres: int = 3  # >= this many genres among near-tied hits => ask a clarifying question
    max_input_chars: int = 500     # input validation limit
    history_turns: int = 20        # short-term memory size (turns kept in session)

    # Personalisation (L5): small additive boosts so relevance still dominates.
    genre_boost: float = 0.05
    author_boost: float = 0.08
    implicit_weight: float = 0.5   # weight added when the user opens a book's details
    explicit_weight: float = 2.0   # weight for an explicitly stated preference

    # Result diversification (L6): maximal marginal relevance over a candidate pool. Off by default.
    diversify: bool = field(default_factory=lambda: _env("BF_DIVERSIFY", "0").strip().lower() in {"1", "true", "yes", "on"})
    mmr_lambda: float = field(default_factory=lambda: float(_env("BF_MMR_LAMBDA", "0.7")))  # 1.0 = pure relevance
    mmr_pool: int = 10             # candidates considered when diversifying
    mmr_min_ratio: float = 0.5     # only candidates scoring >= this share of the best score take part (no filler)

