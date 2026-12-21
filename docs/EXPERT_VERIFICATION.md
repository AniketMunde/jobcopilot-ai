> Historical version notes. These claims are not Phase 1 audit evidence and may be superseded. See [the current audit](audits/PHASE1_BASELINE.md), [architecture](ARCHITECTURE.md) and [scoring limitations](SCORING.md).

# Expert Verification Notes

## Checked in v3

- Python syntax compiled successfully across `app/` and `scripts/`.
- Unit test passes using offline sample connector.
- Streamlit import bug fixed by supporting `resume_profile` and backward-compatible `profile`.
- Date filtering is handled through timezone-safe connector utilities from v2.
- Matching is no longer keyword-only: it uses BGE embeddings and MS MARCO MiniLM reranker when models are installed.
- If models fail to load, app warns the user and uses fallback scoring instead of crashing.

## Why this is stronger than a basic project

Most resume analyzers stop at ATS keyword score. This app includes:

- job discovery
- market intelligence
- model-based matching
- gap prioritization
- application material generation
- tracker workflow
- daily report script

## Known limitations

- Live job quality depends heavily on API keys and Google CSE configuration.
- LinkedIn/StepStone/Xing direct scraping is not included for legal/reliability reasons.
- Local CPU reranking can be slower on large result sets; keep `max_jobs` around 40–80 for laptop use.
- Cover letters are template-based unless an LLM provider is connected later.

## Recommended next upgrades

1. Add Apify/BrightData connector for richer LinkedIn/StepStone coverage.
2. Add PostgreSQL + pgvector for multi-user job history.
3. Add evaluation set: 100 resumes × 500 labeled jobs.
4. Add feedback learning: applied/interview/rejected labels to recalibrate scoring.
5. Add OAuth login and encrypted resume storage.
