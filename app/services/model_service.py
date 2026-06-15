from __future__ import annotations

import os
from functools import lru_cache
from typing import Iterable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5")
RERANKER_MODEL_NAME = os.getenv("RERANKER_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2")
USE_LOCAL_MODELS = os.getenv("USE_LOCAL_MODELS", "true").lower() in {"1", "true", "yes", "y"}


class LocalModelService:
    """Local model gateway with graceful fallback for low-RAM Windows machines.

    Primary path:
      - BAAI/bge-small-en-v1.5 for semantic embeddings
      - cross-encoder/ms-marco-MiniLM-L-6-v2 for reranking top candidates

    Fallback path:
      - TF-IDF cosine, so the app still runs before models are downloaded.
    """

    def __init__(self) -> None:
        self.embedding_model = None
        self.reranker = None
        self.embedding_model_name = EMBEDDING_MODEL_NAME
        self.reranker_model_name = RERANKER_MODEL_NAME
        if USE_LOCAL_MODELS:
            try:
                from sentence_transformers import CrossEncoder, SentenceTransformer

                self.embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu")
                self.reranker = CrossEncoder(RERANKER_MODEL_NAME, device="cpu")
            except Exception:
                self.embedding_model = None
                self.reranker = None

    @property
    def models_loaded(self) -> bool:
        return self.embedding_model is not None

    def embed(self, texts: list[str]) -> np.ndarray:
        safe_texts = [t or "" for t in texts]
        if self.embedding_model is not None:
            vectors = self.embedding_model.encode(
                safe_texts,
                normalize_embeddings=True,
                batch_size=16,
                show_progress_bar=False,
            )
            return np.asarray(vectors, dtype=np.float32)
        vect = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
        return vect.fit_transform(safe_texts).toarray().astype(np.float32)

    def cosine_scores(self, query: str, docs: list[str]) -> list[float]:
        if not docs:
            return []
        if self.embedding_model is not None:
            vectors = self.embed([query] + docs)
            q = vectors[0:1]
            d = vectors[1:]
            return [float(x * 100) for x in cosine_similarity(q, d)[0]]
        vect = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
        mat = vect.fit_transform([query] + docs)
        return [float(x * 100) for x in cosine_similarity(mat[0], mat[1:])[0]]

    def rerank_scores(self, query: str, docs: list[str]) -> list[float]:
        if not docs:
            return []
        if self.reranker is not None:
            raw = self.reranker.predict([(query, d or "") for d in docs])
            arr = np.asarray(raw, dtype=float)
            # sigmoid to 0-100; cross-encoder scores are unbounded logits
            return [float(100 / (1 + np.exp(-x))) for x in arr]
        return self.cosine_scores(query, docs)


@lru_cache(maxsize=1)
def get_model_service() -> LocalModelService:
    return LocalModelService()
