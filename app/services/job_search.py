from __future__ import annotations

from app.connectors.registry import get_connectors
from app.models.schemas import JobPosting


def search_jobs(query: str, locations: list[str], freshness_hours: int, max_jobs: int) -> list[JobPosting]:
    connectors = get_connectors(include_sample=False)
    per_source = max(10, max_jobs // max(1, len(connectors)))
    jobs: list[JobPosting] = []
    seen: set[tuple[str, str, str]] = set()

    for connector in connectors:
        try:
            results = connector.search(query, locations, freshness_hours, per_source)
        except Exception:
            results = []
        for job in results:
            key = (job.title.lower().strip(), job.company.lower().strip(), job.url.lower().strip() or job.location.lower().strip())
            if key in seen:
                continue
            seen.add(key)
            jobs.append(job)
            if len(jobs) >= max_jobs:
                return sorted(jobs, key=lambda j: (j.posted_at is not None, j.posted_at), reverse=True)
    return sorted(jobs, key=lambda j: (j.posted_at is not None, j.posted_at), reverse=True)
