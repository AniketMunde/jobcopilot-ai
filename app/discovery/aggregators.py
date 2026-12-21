"""Permitted optional public feeds with explicit attribution and timestamp semantics."""
from __future__ import annotations
import hashlib
from time import perf_counter
from urllib.parse import urlsplit
from app.discovery.ats import plain_text, stable_id
from app.discovery.identity import normalized
from app.discovery.http import RetrievalError
from app.discovery.models import BoardBatch, SourceResult
from app.models.schemas import JobPosting, JobLocation
from app.utils.datetime_utils import parse_datetime
from app.utils.job_filters import validated_url, canonical_url


class PublicFeedConnector:
    def __init__(self, provider, employers):
        self.provider = self.name = provider
        self.employers = employers

    def fetch(self, client, options):
        diagnostic = SourceResult(source=self.name, provider=self.provider)
        start = perf_counter()
        jobs, cached = [], []
        endpoint = "https://www.arbeitnow.com/api/job-board-api" if self.provider == "arbeitnow" else "https://remotive.com/api/remote-jobs"
        aliases = {normalized(alias): employer for employer in self.employers for alias in [employer.name, *employer.aliases]}
        try:
            client.check_robots(endpoint)
            url = endpoint
            visited = set()
            for page in range(options.max_pages):
                if url in visited:
                    raise RetrievalError("partial", "repeated_pagination_url")
                visited.add(url)
                payload = client.get_json(url, minimum_interval=21600 if self.provider == "remotive" else 3600)
                cached.append(payload.cached)
                diagnostic.fetched_at = min(diagnostic.fetched_at, payload.fetched_at) if diagnostic.fetched_at else payload.fetched_at
                key = "data" if self.provider == "arbeitnow" else "jobs"
                if not isinstance(payload.data, dict) or not isinstance(payload.data.get(key), list):
                    raise RetrievalError("failed", "schema_changed")
                items = payload.data[key]
                diagnostic.received += len(items)
                for item in items:
                    if not isinstance(item, dict):
                        diagnostic.rejected += 1
                        continue
                    external = item.get("slug") or item.get("id")
                    listing = item.get("url") or ""
                    title, company = item.get("title"), item.get("company_name")
                    if (not isinstance(external, (str, int)) or isinstance(external, bool) or not external
                            or not isinstance(title, str) or not title.strip()
                            or not isinstance(company, str) or not company.strip()
                            or not isinstance(listing, str) or not validated_url(listing)):
                        diagnostic.rejected += 1
                        continue
                    try:
                        employer = aliases.get(normalized(company))
                        description = plain_text(item.get("description"))
                        location = item.get("location") if self.provider == "arbeitnow" else item.get("candidate_required_location")
                        timestamp = parse_datetime(item.get("created_at") if self.provider == "arbeitnow" else item.get("publication_date"))
                        job = JobPosting(id=stable_id(self.provider, employer.id if employer else "unverified", external),
                            provider_job_id=str(external), employer_id=employer.id if employer else None, title=title,
                            company=company, location=location or "", structured_locations=[JobLocation(name=location)] if location else [],
                            url=listing, original_url=listing, canonical_url=canonical_url(listing), source=self.provider,
                            source_classification="aggregator", description=description,
                            description_hash=hashlib.sha256(description.encode()).hexdigest(),
                            last_published_at=timestamp,
                            timestamp_provenance={"last_published_at": f"{self.provider}.source_publication_not_employer_original"} if timestamp else {},
                            remote=item.get("remote") is True if self.provider == "arbeitnow" else True,
                            workplace_type="remote" if self.provider == "remotive" or item.get("remote") is True else None,
                            employment_type=item.get("job_type"), salary=item.get("salary"),
                            salary_metadata={"display": item["salary"]} if item.get("salary") else {},
                            source_evidence=[{"attribution": self.provider, "source_url": listing,
                                "public_feed_delay_hours": 24 if self.provider == "remotive" else None}],
                            listing_status="unknown")
                        jobs.append(job)
                        if len(jobs) >= options.per_board_limit:
                            raise RetrievalError("partial", "board_record_budget")
                    except (ValueError, TypeError, KeyError, AttributeError):
                        diagnostic.rejected += 1
                next_url = (payload.data.get("links") or {}).get("next") if self.provider == "arbeitnow" else None
                if not next_url:
                    diagnostic.complete = diagnostic.rejected == 0
                    break
                client._validate(next_url)
                if urlsplit(next_url)[:3] != urlsplit(endpoint)[:3]:
                    raise RetrievalError("restricted", "unapproved_pagination_url")
                url = next_url
            diagnostic.status = ("successful" if jobs else "empty") if diagnostic.complete else "partial"
            diagnostic.reason = "public_feed_snapshot" if diagnostic.complete else "pagination_or_schema_incomplete"
        except RetrievalError as exc:
            diagnostic.status = "partial" if jobs else exc.status
            diagnostic.reason, diagnostic.retry_after_seconds = exc.reason, exc.retry_after
        except Exception:
            diagnostic.status, diagnostic.reason = ("partial" if jobs else "failed"), "source_error"
        diagnostic.from_cache = any(cached)
        diagnostic.requests, diagnostic.cache_hits = client.requests, client.cache_hits
        diagnostic.elapsed_ms = round((perf_counter() - start) * 1000)
        return BoardBatch(jobs=jobs, diagnostic=diagnostic)
