"""Wires the components together (used by the CLI, scripts and tests)."""
from __future__ import annotations

import logging
from pathlib import Path

from .api_source import ApiCatalogue, ApiIndex
from .catalogue import Catalogue
from .config import Settings
from .dialogue import BookFinderAgent
from .embedder import load_encoder
from .index import BookIndex
from .memory import PreferenceStore

log = logging.getLogger(__name__)


def build_agent(user_id: str = "guest", settings: Settings | None = None, rebuild: bool = False,
                log_path: Path | None = None, encoder=None) -> BookFinderAgent:
    s = settings or Settings()
    enc = encoder or load_encoder(s.encoder, s.model_name)
    if s.catalogue_path is None:                      # default: live API, nothing stored locally
        catalogue = ApiCatalogue()
        index = ApiIndex(catalogue, enc)
    else:                                             # offline CSV catalogue + FAISS index
        catalogue = Catalogue.from_csv(s.catalogue_path)
        index = BookIndex(catalogue, enc, s.index_dir)
    status = index.load_or_build(force=rebuild)
    log.info("Index %s (%d books, encoder=%s)", status, len(catalogue), enc.name)
    store = PreferenceStore(s.memory_db)
    return BookFinderAgent(s, catalogue, index, store, user_id, log_path)
