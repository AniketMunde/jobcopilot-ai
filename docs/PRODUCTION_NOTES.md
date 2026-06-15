# Production Notes

## Compliance

- Avoid direct LinkedIn/Indeed scraping.
- Use official APIs, licensed aggregators, RSS/public feeds, or user-provided exports.
- Store only necessary CV data.
- Add consent and deletion controls before deployment.

## Security checklist

- Virus scan uploads.
- File size limits.
- Strip executable content.
- Encrypt CV storage.
- Add auth before public deployment.
- Add rate limits.
- Audit all generated suggestions to prevent fabricated claims.

## Scaling path

MVP:
- Streamlit + SQLite + local scoring.

Production:
- Next.js frontend.
- FastAPI backend.
- PostgreSQL + pgvector.
- Redis queue.
- Celery/Prefect scheduled search.
- LangGraph cloud/worker orchestration.
- Observability with OpenTelemetry.
