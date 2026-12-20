from __future__ import annotations

from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import get_settings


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
        settings = get_settings()
        self.embedding_model_name = settings.embedding_model_name
        self.reranker_model_name = settings.reranker_model_name
        self.status = "disabled" if not settings.use_local_models else "cache_unavailable"
        if settings.use_local_models:
            try:
                from sentence_transformers import CrossEncoder, SentenceTransformer

                self.embedding_model = SentenceTransformer(self.embedding_model_name, device="cpu", local_files_only=True)
                self.reranker = CrossEncoder(self.reranker_model_name, device="cpu", local_files_only=True)
                self.status = "loaded"
            except Exception as exc:
                self.embedding_model = None
                self.reranker = None
                self.status = "package_missing" if isinstance(exc, ModuleNotFoundError) else "load_failed"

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
        try:
            return vect.fit_transform(safe_texts).toarray().astype(np.float32)
        except ValueError as exc:
            if "empty vocabulary" not in str(exc):
                raise
            return np.zeros((len(safe_texts), 1), dtype=np.float32)

    def cosine_scores(self, query: str, docs: list[str]) -> list[float]:
        if not docs:
            return []
        if self.embedding_model is not None:
            vectors = self.embed([query] + docs)
            q = vectors[0:1]
            d = vectors[1:]
            return [float(x * 100) for x in cosine_similarity(q, d)[0]]
        vect = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
        try:
            mat = vect.fit_transform([query] + docs)
        except ValueError as exc:
            if "empty vocabulary" not in str(exc):
                raise
            return [0.0] * len(docs)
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
