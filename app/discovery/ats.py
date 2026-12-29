"""Documented public posting parsers. Ashby retrieval is policy restricted."""
from __future__ import annotations

import hashlib
import html
import re
from threading import local
from time import perf_counter
from urllib.parse import urlsplit, quote
from bs4 import BeautifulSoup
from app.discovery.http import PublicClient, RetrievalError
from app.discovery.models import BoardBatch, Employer, SourceResult
from app.models.schemas import JobPosting, JobLocation
from app.utils.datetime_utils import parse_datetime
from app.utils.job_filters import validated_url, canonical_url


_HTML_PROFILE = local()


def html_milliseconds():
    return getattr(_HTML_PROFILE,"milliseconds",0.0)


def plain_text(value):
    started = perf_counter()
    soup = BeautifulSoup(html.unescape(str(value or "")), "html.parser")
    for tag in soup(["script", "style", "iframe", "form", "noscript"]):
        tag.decompose()
    result = soup.get_text(" ", strip=True)
    _HTML_PROFILE.milliseconds = html_milliseconds()+(perf_counter()-started)*1000
    return result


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


def cheap_text(value):
    # A conservative prefilter only. Final descriptions always use the sanitizer.
    return html.unescape(re.sub(r"<[^>]*>", " ", str(value or "")))


def parse_posting(provider: str, item: dict, employer: Employer, text_parser=plain_text) -> JobPosting | None:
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
        description = text_parser(item.get("content"))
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
        description = text_parser(" ".join(str(x) for x in sections if x))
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
        description = text_parser(item.get("descriptionPlain") or item.get("descriptionHtml"))
        salary = item.get("compensation") or {}
    if not isinstance(salary, dict):
        raise ValueError("Invalid salary metadata")
    unique_locations = {loc.model_dump_json(): loc for loc in locations}
    locations = list(unique_locations.values())
    if workplace is None:
        label = "; ".join(location.name for location in locations)
        if re.search(r"\bhybrid\b",label,re.I):
            workplace = "hybrid"
        elif re.search(r"\b(remote|home[ -]based)\b",label,re.I):
            workplace = "remote"
        elif re.search(r"\bon[ -]?site\b",label,re.I):
            workplace = "onsite"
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

    def _records(self, client, options):
        employer, diagnostic = self.employer, self._diagnostic
        token = quote(employer.board_id, safe="")
        endpoint = (f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true" if employer.provider == "greenhouse"
                    else f"https://{'api.eu.lever.co' if employer.region == 'eu' else 'api.lever.co'}/v0/postings/{token}")
        client.check_robots(endpoint)
        for page in range(options.max_pages):
            url = endpoint if employer.provider == "greenhouse" else endpoint + f"?mode=json&limit=100&skip={page*100}"
            payload = client.get_json(url)
            diagnostic.from_cache = diagnostic.from_cache or payload.cached
            diagnostic.fetched_at = min(diagnostic.fetched_at,payload.fetched_at) if diagnostic.fetched_at else payload.fetched_at
            data = payload.data
            if employer.provider == "greenhouse":
                if not isinstance(data,dict) or not isinstance(data.get("jobs"),list):
                    raise RetrievalError("failed","schema_changed")
                items = data["jobs"]
                self._envelope_complete = data.get("meta",{}).get("total",len(items)) == len(items)
            else:
                if not isinstance(data,list):
                    raise RetrievalError("failed","schema_changed")
                items = data
                self._envelope_complete = True
            diagnostic.received += len(items)
            self._more_pages = employer.provider == "lever" and len(items) == 100
            for position,item in enumerate(items):
                self._raw_remaining = len(items)-position-1
                yield item
            if not self._more_pages:
                return
        raise RetrievalError("partial","pagination_limit")

    def fetch(self, client: PublicClient, options) -> BoardBatch:
        start = perf_counter()
        html_start = html_milliseconds()
        employer = self.employer
        if not hasattr(self,"_diagnostic"):
            self._diagnostic = SourceResult(source=self.name,provider=employer.provider or "unknown",employer_id=employer.id)
            self._jobs = []
            self._done = False
            self.can_resume = False
            self._raw_remaining = 0
            self._more_pages = False
            self._envelope_complete = True
        diagnostic = self._diagnostic
        if employer.policy_status in {"restricted","manual_only","unverified"} or employer.provider == "ashby":
            diagnostic.status,diagnostic.reason = "restricted","source_policy_not_approved"
            return BoardBatch(jobs=[],diagnostic=diagnostic)
        if not employer.enabled:
            diagnostic.status,diagnostic.reason = "disabled","employer_disabled"
            return BoardBatch(jobs=[],diagnostic=diagnostic)
        if not hasattr(self,"_stream"):
            self._stream = self._records(client,options)
        else:
            diagnostic.continuations += 1
        try:
            while len(self._jobs) < options.per_board_limit and not self._done:
                try:
                    item = next(self._stream)
                except StopIteration:
                    self._done = True
                    break
                diagnostic.scanned += 1
                if diagnostic.scanned > options.raw_scan_limit:
                    raise RetrievalError("partial","raw_scan_limit")
                normalize_started = perf_counter()
                try:
                    predicate = getattr(self,"prefilter",None)
                    if predicate and not predicate(item):
                        diagnostic.prefiltered += 1
                    else:
                        job = parse_posting(employer.provider,item,employer)
                        if job:
                            self._jobs.append(job)
                            diagnostic.normalized += 1
                except (ValueError,TypeError,KeyError,AttributeError):
                    diagnostic.rejected += 1
                finally:
                    diagnostic.normalization_ms += (perf_counter()-normalize_started)*1000
                if self._raw_remaining == 0 and not self._more_pages:
                    self._done = True
            self.can_resume = not self._done
            diagnostic.complete = self._done and self._envelope_complete and not diagnostic.rejected and not diagnostic.prefiltered
            if not self._done:
                diagnostic.status,diagnostic.reason = "partial","board_record_budget"
            elif diagnostic.rejected or not self._envelope_complete:
                diagnostic.status,diagnostic.reason = "partial","malformed_records"
            elif diagnostic.prefiltered:
                diagnostic.status,diagnostic.reason = "successful","query_scoped_snapshot"
            else:
                diagnostic.status = "successful" if self._jobs else "empty"
                diagnostic.reason = "public_board_snapshot" if self._jobs else "valid_empty_board"
        except RetrievalError as exc:
            self.can_resume = False
            diagnostic.complete = False
            diagnostic.status = "partial" if self._jobs and exc.status != "restricted" else exc.status
            diagnostic.reason,diagnostic.retry_after_seconds = exc.reason,exc.retry_after
        except Exception:
            self.can_resume = False
            diagnostic.complete = False
            diagnostic.status,diagnostic.reason = ("partial" if self._jobs else "failed"),"source_error"
        diagnostic.requests,diagnostic.cache_hits = client.requests,client.cache_hits
        diagnostic.network_ms,diagnostic.json_decode_ms = client.network_ms,client.json_decode_ms
        diagnostic.html_parse_ms += html_milliseconds()-html_start
        diagnostic.elapsed_ms += round((perf_counter()-start)*1000)
        if not self.can_resume:
            self._stream.close()
        return BoardBatch(jobs=list(self._jobs),diagnostic=diagnostic.model_copy(deep=True))
