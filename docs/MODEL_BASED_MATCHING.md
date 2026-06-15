# Model-Based Matching Upgrade

This v3 version is not a pure rule-based resume matcher.

## Local models

Default local models:

- Embeddings: `BAAI/bge-small-en-v1.5`
- Reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2`

The app uses these models through `app/services/model_service.py`.

## Why two models?

1. `bge-small-en-v1.5` creates semantic embeddings for the resume and every job.
2. `ms-marco-MiniLM-L-6-v2` reranks the top matches by reading resume/job pairs more directly.
3. Skill, experience, role, and education signals are blended after model scoring.

## Local desktop setup

After installing requirements, download models once:

```powershell
python -m scripts.download_models
```

First run may take several minutes because Hugging Face downloads model weights. After that, models load from local cache.

## Low-RAM safety

If model loading fails, the app falls back to TF-IDF so the UI still works. For production accuracy, fix model loading rather than relying on fallback.

## Accuracy notes

The score is now:

- 32% skill overlap
- 24% cross-encoder reranker
- 18% semantic embedding similarity
- 14% experience fit
- 8% role similarity
- 4% education fit

This is stronger than keyword-only matching while still explainable.
