from __future__ import annotations
from app.core.config import get_settings

if __name__ == "__main__":
    try:
        from sentence_transformers import CrossEncoder, SentenceTransformer
    except ImportError:
        raise SystemExit("Install requirements-models.txt before downloading models.") from None
    settings = get_settings()
    print(f"Downloading/loading embedding model: {settings.embedding_model_name}")
    SentenceTransformer(settings.embedding_model_name, device="cpu")
    print(f"Downloading/loading reranker model: {settings.reranker_model_name}")
    CrossEncoder(settings.reranker_model_name, device="cpu")
    print("Models ready in local Hugging Face cache.")
