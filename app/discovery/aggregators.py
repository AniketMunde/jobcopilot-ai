"""Permitted attributed feeds; response/pagination state stays within one bounded sync."""
from __future__ import annotations

import hashlib
import re
from time import perf_counter
from urllib.parse import urlsplit, urlencode
from xml.etree import ElementTree

from app.discovery.ats import plain_text, stable_id, html_milliseconds
from app.discovery.identity import normalized
from app.discovery.http import RetrievalError
from app.discovery.models import BoardBatch, SourceResult
from app.models.schemas import JobPosting, JobLocation
from app.utils.datetime_utils import parse_datetime, utc_now
from app.utils.job_filters import validated_url, canonical_url

ENDPOINTS = {"arbeitnow":"https://www.arbeitnow.com/api/job-board-api",
    "remotive":"https://remotive.com/api/remote-jobs", "jobicy":"https://jobicy.com/api/jobs?count=100",
    "wwr":"https://weworkremotely.com/remote-jobs.rss"}
MINIMUM_REFRESH = {"arbeitnow":3600,"remotive":21600,"jobicy":600,"wwr":3600}


def xml_items(value):
    if not isinstance(value,str) or "\x00" in value or re.search(r"<!\s*(DOCTYPE|ENTITY)",value,re.I):
        raise ValueError("XML declarations/entities are forbidden")
    root = ElementTree.fromstring(value)
    items = []
    for node in root.iter("item"):
        fields = {child.tag.rsplit("}",1)[-1]:child.text or "" for child in node}
        items.append(fields)
        if len(items)>10000:
            raise ValueError("XML item bound")
    if root.tag != "rss":
        raise ValueError("Expected RSS")
    return items


class PublicFeedConnector:
    def __init__(self,provider,employers):
        if provider not in ENDPOINTS:
            raise ValueError("Unsupported public feed")
        self.provider = self.name = provider
        self.employers = employers
        self.aliases = {normalized(alias):e for e in employers for alias in [e.name,*e.aliases]}
        self._jobs = []
        self._diagnostic = SourceResult(source=provider,provider=provider)
        self._done = self.can_resume = False
        self._more_pages = False
        self._raw_remaining = 0

    def parse(self,item,text_parser=plain_text):
        if not isinstance(item,dict):
            raise ValueError("Expected listing object")
        provider = self.provider
        if provider == "jobicy":
            external,listing,title,company = (item.get(k) for k in ("id","url","jobTitle","companyName"))
            location,description = item.get("jobGeo"),item.get("jobDescription")
            published = parse_datetime(item.get("pubDate"))
            employment = item.get("jobType")
            employment = employment[0] if isinstance(employment,list) and len(employment)==1 else None
            salary = {k:item[k] for k in ("salaryMin","salaryMax","salaryCurrency","salaryPeriod") if item.get(k) is not None}
        elif provider == "wwr":
            listing,title = item.get("link"),item.get("title")
            external = item.get("guid") or listing
            company = item.get("company") or "Unknown"
            location,description = item.get("region") or item.get("location"),item.get("description")
            published = parse_datetime(item.get("pubDate"))
            employment,salary = item.get("type"),{}
        else:
            external = item.get("slug") or item.get("id")
            listing,title,company = (item.get(k) for k in ("url","title","company_name"))
            location = item.get("location") if provider == "arbeitnow" else item.get("candidate_required_location")
            description = item.get("description")
            published = parse_datetime(item.get("created_at") if provider == "arbeitnow" else item.get("publication_date"))
            employment = item.get("job_type")
            salary = {"display":item["salary"]} if item.get("salary") else {}
        if (not isinstance(external,(str,int)) or isinstance(external,bool) or not external
                or not isinstance(title,str) or not title.strip() or not isinstance(company,str) or not company.strip()
                or not isinstance(listing,str) or not validated_url(listing)
                or location is not None and not isinstance(location,str)):
            raise ValueError("Missing or invalid feed fields")
        if provider in {"jobicy","wwr"} and urlsplit(listing).hostname != urlsplit(ENDPOINTS[provider]).hostname:
            raise ValueError("Missing required attribution URL")
        employer = self.aliases.get(normalized(company))
        clean = text_parser(description)
        remote = provider != "arbeitnow" or item.get("remote") is True
        expiry = parse_datetime(item.get("expiryDate")) if provider == "jobicy" else None
        evidence = {"attribution": "We Work Remotely" if provider == "wwr" else provider,
            "source_url":listing,"public_feed_delay_hours":24 if provider == "remotive" else 3 if provider == "jobicy" else None}
        categories = item.get("jobIndustry",[]) if provider == "jobicy" else [item.get("category", "")] if provider == "wwr" else item.get("tags",[])
        if isinstance(categories,list) and all(isinstance(value,str) for value in categories):
            evidence["categories"] = categories+([item["category"]] if isinstance(item.get("category"),str) else [])
        if expiry:
            evidence["explicit_expiry"] = expiry.isoformat()
        return JobPosting(id=stable_id(provider,employer.id if employer else "unverified",external),
            provider_job_id=str(external),employer_id=employer.id if employer else None,
            title=title,company=company,location=location or "",
            structured_locations=[JobLocation(name=location)] if location else [],
            url=listing,original_url=listing,canonical_url=canonical_url(listing),source=provider,
            source_classification="aggregator",employer_verified=False,description=clean,
            description_hash=hashlib.sha256(clean.encode()).hexdigest(),
            last_published_at=published,
            timestamp_provenance={"last_published_at":f"{provider}.source_publication; employer original unverified"} if published else {},
            remote=remote,workplace_type="remote" if remote else None,remote_eligibility=location if remote else None,
            employment_type=employment,salary=item.get("salary") if provider in {"arbeitnow","remotive"} else None,
            salary_metadata=salary,seniority=item.get("jobLevel") if provider == "jobicy" else None,
            source_evidence=[evidence],listing_status="closed" if expiry and expiry<=utc_now() else "unknown")

    def _records(self,client,options):
        diagnostic = self._diagnostic
        endpoint = ENDPOINTS[self.provider]
        if self.provider == "jobicy" and getattr(self,"server_tag",None):
            endpoint += "&"+urlencode({"tag":self.server_tag})
        client.check_robots(endpoint)
        url,visited = endpoint,set()
        for page in range(options.max_pages):
            if url in visited:
                raise RetrievalError("partial","repeated_pagination_url")
            visited.add(url)
            payload = client.get_json(url,minimum_interval=MINIMUM_REFRESH[self.provider],
                **({"response_format":"xml"} if self.provider == "wwr" else {}))
            diagnostic.from_cache = diagnostic.from_cache or payload.cached
            diagnostic.fetched_at = min(diagnostic.fetched_at,payload.fetched_at) if diagnostic.fetched_at else payload.fetched_at
            data = payload.data
            if not isinstance(data,dict):
                raise RetrievalError("failed","schema_changed")
            if self.provider == "wwr":
                try:
                    items = xml_items(data.get("xml"))
                except (ValueError,ElementTree.ParseError):
                    raise RetrievalError("failed","invalid_or_unsafe_xml") from None
                next_url = None
            else:
                items = data.get("data" if self.provider == "arbeitnow" else "jobs")
                if not isinstance(items,list) or data.get("success") is False:
                    raise RetrievalError("failed","schema_changed")
                next_url = (data.get("links") or {}).get("next") if self.provider == "arbeitnow" else None
                if self.provider == "jobicy":
                    cursor = data.get("nextCursor")
                    if cursor is not None and (not isinstance(cursor,str) or len(cursor)>8192):
                        raise RetrievalError("failed","schema_changed")
                    next_url = endpoint+"&"+urlencode({"cursor":cursor}) if cursor else None
                    if data.get("hasMore") and not cursor:
                        raise RetrievalError("partial","cursor_missing")
            diagnostic.received += len(items)
            self._more_pages = bool(next_url)
            for position,item in enumerate(items):
                self._raw_remaining = len(items)-position-1
                yield item
            if not next_url:
                return
            client._validate(next_url)
            if urlsplit(next_url)[:3] != urlsplit(endpoint)[:3]:
                raise RetrievalError("restricted","unapproved_pagination_url")
            url = next_url
        raise RetrievalError("partial","pagination_limit")

    def fetch(self,client,options):
        start = perf_counter()
        html_start = html_milliseconds()
        diagnostic = self._diagnostic
        if not hasattr(self,"_stream"):
            self._stream = self._records(client,options)
        else:
            diagnostic.continuations += 1
        try:
            while len(self._jobs)<options.per_board_limit and not self._done:
                try:
                    item = next(self._stream)
                except StopIteration:
                    self._done = True
                    break
                diagnostic.scanned += 1
                if diagnostic.scanned>options.raw_scan_limit:
                    raise RetrievalError("partial","raw_scan_limit")
                normalize_started = perf_counter()
                try:
                    if getattr(self,"prefilter",None) and not self.prefilter(item):
                        diagnostic.prefiltered += 1
                    else:
                        self._jobs.append(self.parse(item))
                        diagnostic.normalized += 1
                except (ValueError,TypeError,KeyError,AttributeError):
                    diagnostic.rejected += 1
                finally:
                    diagnostic.normalization_ms += (perf_counter()-normalize_started)*1000
                if not self._raw_remaining and not self._more_pages:
                    self._done = True
            self.can_resume = not self._done
            diagnostic.complete = self._done and not diagnostic.rejected and not diagnostic.prefiltered
            if not self._done:
                diagnostic.status,diagnostic.reason = "partial","board_record_budget"
            elif diagnostic.rejected:
                diagnostic.status,diagnostic.reason = "partial","malformed_records"
            else:
                diagnostic.status = "successful" if self._jobs or diagnostic.prefiltered else "empty"
                diagnostic.reason = "query_scoped_snapshot" if diagnostic.prefiltered else "public_feed_snapshot"
        except RetrievalError as exc:
            self.can_resume = False
            diagnostic.complete = False
            diagnostic.status,diagnostic.reason = ("partial" if self._jobs else exc.status),exc.reason
            diagnostic.retry_after_seconds = exc.retry_after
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
