"""Documented public posting parsers. Ashby retrieval is policy restricted."""
from __future__ import annotations

import hashlib
import html
from time import perf_counter
from urllib.parse import urlsplit, quote
from bs4 import BeautifulSoup
from app.discovery.http import PublicClient, RetrievalError
from app.discovery.models import BoardBatch, Employer, SourceResult
from app.models.schemas import JobPosting, JobLocation
from app.utils.datetime_utils import parse_datetime
from app.utils.job_filters import validated_url, canonical_url


def plain_text(value):
    soup = BeautifulSoup(html.unescape(str(value or "")), "html.parser")
    for tag in soup(["script", "style", "iframe", "form", "noscript"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def stable_id(provider, employer_id, external_id):
    return "job_" + hashlib.sha256(f"{provider}|{employer_id}|{external_id}".encode()).hexdigest()[:24]


def official_link(value, employer):
    if not validated_url(value):
        return ""
    p = urlsplit(value)
    host = p.hostname or ""
    if host == employer.corporate_domain or host.endswith("." + employer.corporate_domain):
        return value
    allowed = {"greenhouse": {"boards.greenhouse.io", "job-boards.greenhouse.io"},
               "lever": {"jobs.lever.co"} if employer.region == "global" else {"jobs.eu.lever.co"},
               "ashby": {"jobs.ashbyhq.com"}}
    if host in allowed.get(employer.provider, set()) and p.path.split("/")[1:2] == [employer.board_id]:
        return value
    return ""


def parse_posting(provider: str, item: dict, employer: Employer) -> JobPosting | None:
    if not isinstance(item, dict):
        raise ValueError("Posting must be an object")
    if provider == "ashby" and item.get("isListed") is not True:
        return None
    if provider == "greenhouse" and item.get("internal_job_id", "not-supplied") is None:
        return None  # Prospect/talent pool is not a vacancy.
    external = item.get("id")
    listing = item.get("absolute_url") if provider == "greenhouse" else item.get("hostedUrl") if provider == "lever" else item.get("jobUrl")
    if provider == "ashby" and not external and listing:
        external = urlsplit(listing).path.rstrip("/").split("/")[-1]
    title = item.get("title") if provider != "lever" else item.get("text")
    if (not external or isinstance(external, (bool, dict, list))
            or not isinstance(title, str) or not title.strip()):
        raise ValueError("Missing stable posting ID or title")
    if not isinstance(listing, str) or not official_link(listing, employer):
        raise ValueError("Unverified listing URL")
    application = (item.get("applyUrl") if provider in {"lever", "ashby"} else listing) or ""
    if application and not official_link(application, employer):
        raise ValueError("Unverified application URL")
    locations = []
    workplace = None
    employment = None
    salary = {}
    original = last_published = updated = None
    provenance = {}
    if provider == "greenhouse":
        loc = item.get("location") or {}
        if isinstance(loc, dict) and loc.get("name"):
            locations.append(JobLocation(name=loc["name"]))
        # Only explicitly supplied values: offices/region/company location do not prove job eligibility.
        for value in item.get("locations", []):
            if isinstance(value, dict) and value.get("name"):
                locations.append(JobLocation(name=value["name"], city=value.get("city"),
                    country_code=value.get("country_code"), region=value.get("region")))
        description = plain_text(item.get("content"))
        original = parse_datetime(item.get("first_published"))
        updated = parse_datetime(item.get("updated_at"))
        if original:
            provenance["original_published_at"] = "greenhouse.first_published"
        if updated:
            provenance["source_updated_at"] = "greenhouse.updated_at"
    elif provider == "lever":
        categories = item.get("categories") or {}
        if not isinstance(categories, dict):
            raise ValueError("Invalid categories")
        names = categories.get("allLocations") or ([categories["location"]] if categories.get("location") else [])
        if not isinstance(names, list):
            raise ValueError("Invalid locations")
        locations = [JobLocation(name=name) for name in names if isinstance(name, str) and name]
        employment = categories.get("commitment")
        workplace = {"remote": "remote", "hybrid": "hybrid", "on-site": "onsite", "onsite": "onsite"}.get(item.get("workplaceType"))
        sections = [item.get("descriptionPlain") or item.get("description"), item.get("additionalPlain") or item.get("additional")]
        sections += [(x.get("text", "") + " " + x.get("content", "")) for x in item.get("lists", []) if isinstance(x, dict)]
        description = plain_text(" ".join(str(x) for x in sections if x))
        salary = item.get("salaryRange") or {}
        # createdAt is creation in Lever, not documented original publication.
        created = parse_datetime(item.get("createdAt"))
        if created:
            provenance["source_created_at"] = created.isoformat() + " (not publication)"
    else:
        address = (item.get("address") or {}).get("postalAddress") or {}
        if item.get("location"):
            locations.append(JobLocation(name=item["location"], city=address.get("addressLocality"),
                region=address.get("addressRegion"), country_code=address.get("addressCountry")))
        for location in item.get("secondaryLocations", []):
            address = location.get("address") or {}
            if location.get("location"):
                locations.append(JobLocation(name=location["location"], city=address.get("addressLocality"),
                    region=address.get("addressRegion"), country_code=address.get("addressCountry")))
        workplace = {"OnSite": "onsite", "Remote": "remote", "Hybrid": "hybrid"}.get(item.get("workplaceType"))
        employment = item.get("employmentType")
        last_published = parse_datetime(item.get("publishedAt"))
        if last_published:
            provenance["last_published_at"] = "ashby.publishedAt (last publication, may be a repost)"
        description = plain_text(item.get("descriptionPlain") or item.get("descriptionHtml"))
        salary = item.get("compensation") or {}
    if not isinstance(salary, dict):
        raise ValueError("Invalid salary metadata")
    unique_locations = {loc.model_dump_json(): loc for loc in locations}
    locations = list(unique_locations.values())
    external = str(external)
    return JobPosting(
        id=stable_id(provider, employer.id, external), provider_job_id=external, employer_id=employer.id,
        title=item["text"] if provider == "lever" else item["title"], company=employer.name,
        location="; ".join(loc.name for loc in locations), structured_locations=locations,
        country_codes=sorted({loc.country_code for loc in locations if loc.country_code}),
        url=application or listing, original_url=listing, application_url=application,
        canonical_url=canonical_url(listing), source=provider, source_classification="official",
        employer_verified=employer.enabled and employer.policy_status == "public_read_local_only",
        description=description, description_hash=hashlib.sha256(description.encode()).hexdigest(),
        posted_at=original, original_published_at=original, last_published_at=last_published,
        source_updated_at=updated, timestamp_provenance=provenance,
        workplace_type=workplace, remote=workplace == "remote",
        employment_type=employment, salary_metadata=salary,
        salary=salary.get("compensationTierSummary") if provider == "ashby" else None,
        listing_status="active", requisition_id=str(item["requisition_id"]) if item.get("requisition_id") else None,
        source_evidence=[{"employer_evidence": employer.evidence_url, "board_url": employer.observed_board_url,
                          "policy_evidence": employer.policy_evidence_url}],
    )


class OfficialConnector:
    def __init__(self, employer: Employer):
        self.employer = employer
        self.name = f"{employer.provider}:{employer.id}"

    def fetch(self, client: PublicClient, options) -> BoardBatch:
        employer = self.employer
        start = perf_counter()
        diagnostic = SourceResult(source=self.name, provider=employer.provider or "unknown", employer_id=employer.id)
        jobs = []
        if employer.policy_status in {"restricted", "manual_only", "unverified"} or employer.provider == "ashby":
            diagnostic.status, diagnostic.reason = "restricted", "source_policy_not_approved"
            return BoardBatch(jobs=jobs, diagnostic=diagnostic)
        if not employer.enabled:
            diagnostic.status, diagnostic.reason = "disabled", "employer_disabled"
            return BoardBatch(jobs=jobs, diagnostic=diagnostic)
        provider = employer.provider
        token = quote(employer.board_id, safe="")
        endpoint = (f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true" if provider == "greenhouse"
                    else f"https://{'api.eu.lever.co' if employer.region == 'eu' else 'api.lever.co'}/v0/postings/{token}")
        cached = []
        try:
            client.check_robots(endpoint)
            for page in range(options.max_pages):
                url = endpoint if provider == "greenhouse" else endpoint + f"?mode=json&limit=100&skip={page*100}"
                payload = client.get_json(url)
                cached.append(payload.cached)
                diagnostic.fetched_at = min(diagnostic.fetched_at, payload.fetched_at) if diagnostic.fetched_at else payload.fetched_at
                data = payload.data
                if provider == "greenhouse":
                    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
                        raise RetrievalError("failed", "schema_changed")
                    items = data["jobs"]
                else:
                    if not isinstance(data, list):
                        raise RetrievalError("failed", "schema_changed")
                    items = data
                diagnostic.received += len(items)
                malformed = 0
                for item in items:
                    if len(jobs) >= options.per_board_limit:
                        raise RetrievalError("partial", "board_record_budget")
                    try:
                        job = parse_posting(provider, item, employer)
                        if job:
                            jobs.append(job)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        malformed += 1
                diagnostic.rejected += malformed
                if malformed:
                    diagnostic.reason = "malformed_records"
                if provider == "greenhouse":
                    total = data.get("meta", {}).get("total")
                    diagnostic.complete = (total is None or total == len(items)) and not malformed
                    break
                if len(items) < 100:
                    diagnostic.complete = diagnostic.rejected == 0
                    break
                if len(jobs) >= options.per_board_limit:
                    raise RetrievalError("partial", "board_record_budget")
            if not diagnostic.complete:
                diagnostic.status = "partial"
                if diagnostic.reason == "no_matching_jobs":
                    diagnostic.reason = "pagination_or_schema_incomplete"
            else:
                diagnostic.status = "successful" if jobs else "empty"
                diagnostic.reason = "public_board_snapshot" if jobs else "valid_empty_board"
        except RetrievalError as exc:
            diagnostic.status = "partial" if jobs and exc.status not in {"restricted"} else exc.status
            diagnostic.reason = exc.reason
            diagnostic.retry_after_seconds = exc.retry_after
        except Exception:
            diagnostic.status = "partial" if jobs else "failed"
            diagnostic.reason = "source_error"
        diagnostic.requests, diagnostic.cache_hits = client.requests, client.cache_hits
        diagnostic.from_cache = any(cached)
        diagnostic.elapsed_ms = round((perf_counter() - start) * 1000)
        return BoardBatch(jobs=jobs, diagnostic=diagnostic)
