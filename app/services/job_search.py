from __future__ import annotations

from dataclasses import dataclass, asdict
from time import perf_counter

import requests

from app.connectors.registry import get_connectors
from app.core.config import get_settings
from app.models.schemas import JobPosting
from app.utils.datetime_utils import is_fresh, ensure_aware_utc
from app.utils.job_filters import canonical_url, matches_location, matches_query


@dataclass
class SourceDiagnostic:
    source: str
    status: str
    reason: str
    received: int = 0
    accepted: int = 0
    rejected: int = 0
    duplicates: int = 0
    elapsed_ms: int = 0


class SearchResults(list):
    """List-compatible return value; diagnostics belong to this call, never global state."""
    def __init__(self, jobs=(), diagnostics=()):
        super().__init__(jobs)
        self.diagnostics = [asdict(d) for d in diagnostics]


KEYS = {
    "adzuna": ("adzuna_app_id", "adzuna_app_key"),
    "jooble": ("jooble_api_key",),
    "google_cse": ("google_cse_api_key", "google_cse_id"),
}


def search_jobs(query: str, locations: list[str], freshness_hours: int, max_jobs: int) -> SearchResults:
    connectors = get_connectors(include_sample=False)
    per_source = max(10, max_jobs // max(1, len(connectors)))
    jobs: list[JobPosting] = []
    diagnostics = []
    seen_urls: set[str] = set()
    seen_roles: set[tuple[str, str, str]] = set()
    settings = get_settings()
    for connector in connectors:
        start = perf_counter()
        diag = SourceDiagnostic(connector.name, "empty", "no_matching_jobs")
        diagnostics.append(diag)
        required = KEYS.get(connector.name, ())
        configured = [bool(getattr(settings, key)) for key in required]
        if configured and not all(configured):
            diag.status = "configuration_error" if any(configured) else "skipped"
            diag.reason = "incomplete_credentials" if any(configured) else "credentials_not_configured"
            continue
        try:
            results = connector.search(query, locations, freshness_hours, per_source)
            diag.received = len(results)
            for original in results:
                job = original.model_copy(update={"source": connector.name, "posted_at": ensure_aware_utc(original.posted_at)})
                if (not canonical_url(job.url) or not is_fresh(job.posted_at, freshness_hours)
                        or not matches_query(query, job.title, job.description)
                        or not matches_location(locations, job.location, job.country, job.remote)):
                    diag.rejected += 1
                    continue
                url_key = canonical_url(job.url)
                role_key = tuple(" ".join(v.casefold().split()) for v in (job.title, job.company, job.location))
                if url_key in seen_urls or (job.company and role_key in seen_roles):
                    diag.duplicates += 1
                    continue
                seen_urls.add(url_key)
                seen_roles.add(role_key)
                jobs.append(job)
                diag.accepted += 1
            if diag.accepted:
                diag.status, diag.reason = "successful", "matching_jobs"
            elif diag.received:
                diag.reason = "filtered_or_duplicate_jobs"
        except requests.Timeout:
            diag.status, diag.reason = "timeout", "request_timeout"
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else None
            diag.status = "configuration_error" if code in {401, 403} else "failed"
            diag.reason = f"http_{code}" if code else "http_error"
        except Exception:
            # URLs, response bodies, credentials and exception strings are deliberately excluded.
            diag.status, diag.reason = "failed", "source_error"
        finally:
            diag.elapsed_ms = round((perf_counter() - start) * 1000)
    jobs.sort(key=lambda j: j.posted_at, reverse=True)
    return SearchResults(jobs[:max_jobs], diagnostics)
