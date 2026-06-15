from __future__ import annotations
from sentence_transformers import CrossEncoder, SentenceTransformer

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

if __name__ == "__main__":
    print(f"Downloading/loading embedding model: {EMBEDDING_MODEL}")
    SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    print(f"Downloading/loading reranker model: {RERANKER_MODEL}")
    CrossEncoder(RERANKER_MODEL, device="cpu")
    print("Models ready in local Hugging Face cache.")
