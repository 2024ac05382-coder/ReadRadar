"""Sentence encoders for semantic retrieval (L6).

Primary:  sentence-transformers/all-MiniLM-L6-v2 (384-d, CPU friendly).
Fallback: offline encoder used only when MiniLM cannot be downloaded/loaded (e.g. no internet):
          SIF-weighted spaCy en_core_web_md word vectors concatenated with a TF-IDF term vector,
          so one FAISS inner product = 0.6 * word-vector cosine + 0.4 * term cosine.

Both return L2-normalised float32 vectors so FAISS inner product == cosine similarity.
"""
from __future__ import annotations

import logging

import numpy as np

log = logging.getLogger(__name__)


# Words that describe the *request*, not the book's content. Ignored by the fallback encoder
# (MiniLM handles them itself because it encodes whole sentences in context).
REQUEST_WORDS = {"book", "books", "novel", "novels", "story", "stories", "read", "reading", "recommend",
                 "suggest", "something", "good", "nice", "great", "want", "looking", "find", "show",
                 "please", "like", "title", "titles", "kind", "sort", "type"}


def _l2_normalise(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (x / norms).astype("float32")


class MiniLMEncoder:
    name = "minilm"
    # Cosine below this for the best hit => "I am not confident" clarification.
    low_confidence = 0.25
    # Hits within this distance of the best score count as "near-tied"; if they span >=3 genres
    # the request is ambiguous and the bot asks which genre the user means.
    ambiguity_spread = 0.06

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # heavy import, done lazily
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()

    def is_low_confidence(self, query: str, top_score: float) -> bool:
        return top_score < self.low_confidence

    def fit(self, corpus: list[str]) -> None:  # nothing to fit for a pretrained encoder
        return None

    def state(self) -> dict:
        return {}

    def load_state(self, state: dict) -> None:
        return None

    def encode(self, texts: list[str]) -> np.ndarray:
        vecs = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vecs, dtype="float32")


class HFApiEncoder(MiniLMEncoder):
    """Same model, but embeddings are computed by the Hugging Face Inference API (no local download).

    Needs a token in the HF_TOKEN environment variable. Vectors are L2-normalised locally.
    """
    name = "hf-api"

    def __init__(self, model_name: str):
        import os
        from huggingface_hub import InferenceClient
        token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
        if not token:
            raise RuntimeError("HF_TOKEN environment variable is not set")
        self.model_name = model_name
        self.client = InferenceClient(model=model_name, token=token)
        self.dim = int(self.encode(["dimension probe"]).shape[1])

    def encode(self, texts: list[str]) -> np.ndarray:
        vecs = self.client.feature_extraction(texts)
        arr = np.asarray(vecs, dtype="float32")
        if arr.ndim == 1:
            arr = arr[None, :]
        return _l2_normalise(arr)


class SpacyVectorEncoder:
    """Offline fallback: SIF-style sentence vectors from spaCy word vectors.

    vector(text) = IDF-weighted mean of content-word vectors, minus the catalogue mean and
    its first principal component (Arora et al., 2017, "A simple but tough-to-beat baseline").
    IDF is learned from the catalogue so rare, topical words ("ocean", "dragon") dominate
    over common ones ("young", "friendly").
    """
    name = "spacy-md"
    low_confidence = 0.18
    ambiguity_spread = 0.06
    w_vec, w_tfidf = 0.6, 0.4

    def __init__(self, model_name: str = "en_core_web_md"):
        import spacy
        self.model_name = model_name
        self.nlp = spacy.load(model_name, disable=["parser", "ner", "tagger", "lemmatizer", "attribute_ruler"])
        self.vec_dim = self.nlp.vocab.vectors_length
        self.dim = self.vec_dim
        self.mean: np.ndarray | None = None
        self.pc: np.ndarray | None = None
        self.idf: dict[str, float] = {}
        self.default_idf = 1.0
        self.vocab: dict[str, int] = {}

    @staticmethod
    def _stem(w: str) -> str:
        for suf in ("ies", "es", "s"):
            if len(w) > 4 and w.endswith(suf):
                return w[: -len(suf)] + ("y" if suf == "ies" else "")
        return w

    def _tfidf(self, text: str) -> np.ndarray:
        v = np.zeros(len(self.vocab), dtype="float32")
        for t in self._tokens(text):
            j = self.vocab.get(self._stem(t.lower_))
            if j is not None:
                v[j] += self.idf.get(t.lower_, self.default_idf)
        n = np.linalg.norm(v)
        return v / n if n else v

    def _tokens(self, text: str):
        return [t for t in self.nlp(text) if t.has_vector and t.is_alpha and not t.is_stop
                and t.lower_ not in REQUEST_WORDS]

    def _raw(self, text: str) -> np.ndarray:
        toks = self._tokens(text)
        if not toks:
            return np.zeros(self.vec_dim, dtype="float32")
        w = np.array([self.idf.get(t.lower_, self.default_idf) for t in toks], dtype="float32")
        v = np.vstack([t.vector for t in toks])
        return (w[:, None] * v).sum(axis=0) / w.sum()

    def is_low_confidence(self, query: str, top_score: float) -> bool:
        """Averaged word vectors give noisy similarities for words the catalogue never uses
        (e.g. 'chromodynamics'), so with zero term overlap a higher bar applies."""
        if top_score < self.low_confidence:
            return True
        overlap = any(self._stem(t.lower_) in self.vocab for t in self._tokens(query))
        return not overlap and top_score < 0.40

    def fit(self, corpus: list[str]) -> None:
        n = len(corpus)
        df: dict[str, int] = {}
        for text in corpus:
            for word in {t.lower_ for t in self._tokens(text)}:
                df[word] = df.get(word, 0) + 1
        self.idf = {w: float(np.log((n + 1) / (c + 1)) + 1.0) for w, c in df.items()}
        # unseen query words get the median IDF: informative, but not allowed to dominate
        self.default_idf = float(np.median(list(self.idf.values()))) if self.idf else 1.0
        raw = np.vstack([self._raw(t) for t in corpus])
        self.mean = raw.mean(axis=0)
        centred = raw - self.mean
        _, _, vt = np.linalg.svd(centred, full_matrices=False)
        self.pc = vt[0]
        stems = sorted({self._stem(w) for w in df})
        self.vocab = {w: i for i, w in enumerate(stems)}
        self.dim = self.vec_dim + len(self.vocab)

    def state(self) -> dict:
        return {"mean": None if self.mean is None else self.mean.tolist(),
                "pc": None if self.pc is None else self.pc.tolist(),
                "idf": self.idf, "default_idf": self.default_idf, "vocab": self.vocab}

    def load_state(self, state: dict) -> None:
        if state.get("mean") is not None:
            self.mean = np.asarray(state["mean"], dtype="float32")
        if state.get("pc") is not None:
            self.pc = np.asarray(state["pc"], dtype="float32")
        self.idf = state.get("idf", {})
        self.default_idf = state.get("default_idf", 1.0)
        self.vocab = state.get("vocab", {})

    def encode(self, texts: list[str]) -> np.ndarray:
        raw = np.vstack([self._raw(t) for t in texts]).astype("float32")
        if self.mean is not None:
            raw = raw - self.mean
        if self.pc is not None:
            raw = raw - np.outer(raw @ self.pc, self.pc)
        sem = _l2_normalise(raw)
        if not self.vocab:
            return sem
        lex = np.vstack([self._tfidf(t) for t in texts]).astype("float32")
        out = np.hstack([np.sqrt(self.w_vec) * sem, np.sqrt(self.w_tfidf) * lex])
        return _l2_normalise(out)


def load_encoder(preference: str, model_name: str):
    """preference: 'auto' | 'minilm' | 'hf-api' | 'spacy'."""
    preference = preference.lower()
    if preference == "hf-api":
        enc = HFApiEncoder(model_name)
        log.info("Using Hugging Face Inference API for %s", model_name)
        return enc
    if preference in ("auto", "minilm"):
        try:
            enc = MiniLMEncoder(model_name)
            log.info("Loaded encoder %s", model_name)
            return enc
        except Exception as exc:  # network / model download / import failure
            if preference == "minilm":
                raise
            log.warning("MiniLM unavailable (%s); falling back to spaCy vectors", type(exc).__name__)
    enc = SpacyVectorEncoder()
    log.info("Loaded fallback encoder en_core_web_md")
    return enc
