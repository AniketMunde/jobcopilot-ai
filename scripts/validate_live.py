"""Opt-in permitted live validation; no CV input, model use, or application submission."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import tracemalloc
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.discovery.ats import official_link, plain_text
from app.discovery.catalog import Catalog
from app.discovery.engine import discover_jobs
from app.discovery.http import USER_AGENT
from app.discovery.models import DiscoveryOptions
from app.discovery.query import matches
from app.discovery.registry import load_registry
from app.discovery.network_safety import public_target


def check_links(jobs, employers, count, timeout=8):
    results, robots = [], {}
    board_by_id = {employer.id: employer for employer in employers}
    session = requests.Session()
    session.trust_env = False
    remaining = max(1, count * 2 + 5)
    started = time.monotonic()
    try:
        # Spread inspected links across employers rather than sampling only the largest board.
        selected = []
        groups = {}
        for job in jobs:
            groups.setdefault(job.employer_id, []).append(job)
        while len(selected) < count and any(groups.values()):
            for employer_id in sorted(groups):
                if groups[employer_id] and len(selected) < count:
                    selected.append(groups[employer_id].pop(0))
        for job in selected:
            record = {"job_id": job.id, "employer_id": job.employer_id,
                      "provider": job.source, "url": job.application_url or job.url,
                      "status": "unverified", "http_status": None, "title_present": None}
            employer = board_by_id[job.employer_id]
            url = official_link(record["url"], employer)
            if not url or not public_target(url) or remaining <= 0 or time.monotonic() - started > 120:
                record["reason"] = "policy_or_request_budget"
                results.append(record)
                continue
            host = urlsplit(url).hostname
            try:
                if host not in robots:
                    remaining -= 1
                    with session.get(f"https://{host}/robots.txt", headers={"User-Agent":USER_AGENT},
                                     timeout=timeout, allow_redirects=False, stream=True) as response:
                        if response.status_code in {404,410}:
                            robots[host] = None
                        elif response.status_code == 200:
                            body = bytearray()
                            for chunk in response.iter_content(chunk_size=65536):
                                body.extend(chunk)
                                if len(body) > 256000:
                                    raise ValueError("robots_size_limit")
                            parser = RobotFileParser()
                            parser.parse(body.decode("utf-8",errors="replace").splitlines())
                            robots[host] = parser
                        else:
                            robots[host] = False
                policy = robots[host]
                if policy is False or (policy is not None and not policy.can_fetch(USER_AGENT,url)):
                    record["reason"] = "robots_denied_or_unverified"
                    results.append(record)
                    continue
                remaining -= 1
                with session.get(url, headers={"User-Agent":USER_AGENT}, timeout=timeout,
                                 allow_redirects=False, stream=True) as response:
                    record["http_status"] = response.status_code
                    if response.status_code == 429:
                        record["reason"] = "rate_limited_no_retry"
                        results.append(record)
                        break
                    if response.status_code == 200:
                        body = bytearray()
                        for chunk in response.iter_content(chunk_size=65536):
                            body.extend(chunk)
                            if len(body) >= 512000:
                                break
                        content = plain_text(body.decode("utf-8",errors="replace"))
                        record["title_present"] = job.title.casefold() in content.casefold()
                        record["employer_text_present"] = job.company.casefold() in content.casefold()
                        record["location_text_present"] = (job.location.casefold() in content.casefold()) if job.location else None
                        record["status"] = "verified_200_with_title" if record["title_present"] else "http_200_content_unverified"
                        record["reason"] = "public_get_no_submission"
                    else:
                        record["reason"] = "redirect_not_followed" if 300 <= response.status_code < 400 else "http_error"
            except (requests.RequestException, ValueError):
                record["reason"] = "request_or_policy_error"
            results.append(record)
    finally:
        session.close()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Explicit opt-in to bounded public network reads")
    parser.add_argument("--employers", nargs="*", default=[])
    parser.add_argument("--max-requests", type=int, default=40)
    parser.add_argument("--links", type=int, default=12)
    parser.add_argument("--output", default="app/data/live_validation/results.json")
    args = parser.parse_args()
    if not args.live:
        parser.error("Use --live to authorize public GET validation; this command never accepts a CV.")
    if not 0 <= args.links <= 20:
        parser.error("--links must be 0..20")
    root = Path("app/data/live_validation")
    root.mkdir(parents=True, exist_ok=True)
    # This file is separate from the owner's tracker and default catalog.
    bind = create_engine("sqlite:///" + (root / "catalog.db").as_posix(), connect_args={"check_same_thread":False})
    catalog = Catalog(bind)
    settings = get_settings()
    settings.discovery_cache_dir = str(root / "cache")
    employers = load_registry()
    options = DiscoveryOptions(employer_ids=args.employers, freshness_mode="available",
        retrieval_limit=5000, per_board_limit=1000, max_requests=args.max_requests,
        max_workers=3, deadline_seconds=90, timeout_seconds=10, max_retries=1)
    tracemalloc.start()
    cpu_start = time.process_time()
    start = time.perf_counter()
    first = discover_jobs("*",[],24,5000,options,registry=employers,catalog=catalog)
    elapsed = time.perf_counter() - start
    cpu = time.process_time() - cpu_start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    # A second run measures actual cache behavior; each run retains its own request ceiling.
    second = discover_jobs("*",[],24,5000,options,registry=employers,catalog=catalog)
    links = check_links(first,employers,args.links)
    inspected = list(first)[:50]
    known_original = sum(job.original_published_at is not None for job in first)
    known_last = sum(job.last_published_at is not None for job in first)
    attempted = [d for d in first.diagnostics if d["requests"] > 0]
    failed = [d for d in attempted if d["status"] not in {"successful","empty"}]
    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "synthetic": False, "cv_used": False, "submissions": 0,
        "registry": {"investigated":len(employers),"enabled":sum(e.enabled for e in employers),
                     "providers_enabled":sorted({e.provider for e in employers if e.enabled})},
        "cold_run":first.statistics,"warm_run":second.statistics,
        "source_diagnostics":first.diagnostics,"warm_source_diagnostics":second.diagnostics,
        "provider_coverage":first.coverage,
        "evaluation": {
            "unique_listings":len(first), "listings_evaluated_for_metadata":len(inspected),
            "official_application_links":sum(job.employer_verified and bool(job.application_url) for job in first),
            "original_publication_timestamps":known_original,"last_publication_timestamps":known_last,
            "source_updated_timestamps":sum(job.source_updated_at is not None for job in first),
            "unknown_original_dates_rejected_by_verified_mode":sum(
                job.original_published_at is None and not matches(job,"*",[],24,
                DiscoveryOptions(freshness_mode="verified_publication")) for job in inspected),
            "network_sources_attempted":len(attempted),"source_failures_or_partial":len(failed),
            "source_failure_definition":"attempted source with a status other than successful or valid empty",
            "retrieval_wall_seconds":round(elapsed,4),"retrieval_cpu_seconds":round(cpu,4),
            "python_tracemalloc_peak_bytes":peak,"memory_scope":"Python allocations only; not process RSS or model memory",
            "manual_duplicate_leakage":"not yet labeled","independent_location_accuracy":"not yet labeled",
            "cache_observation":"See actual cold/warm request/cache-hit counters; no-cache directives are respected",
        },
        "link_sample":links,
        "representative_records":[{"id":job.id,"employer_id":job.employer_id,"provider":job.source,
            "title":job.title,"location":job.location,"workplace_type":job.workplace_type,
            "original_published_at":job.original_published_at.isoformat() if job.original_published_at else None,
            "source_updated_at":job.source_updated_at.isoformat() if job.source_updated_at else None,
            "application_url":job.application_url,"timestamp_provenance":job.timestamp_provenance}
            for job in first[:12]],
        "limits":["Ashby retrieval restricted by provider integration guidance",
                  "No original publication date inferred from Greenhouse updated_at or Lever createdAt",
                  "No copyrighted descriptions, recruiter contacts, private CV data or credentials in this report",
                  "HTTP 200 plus title presence is not a guarantee of application acceptance",
                  "Per-run request ceiling includes robots and retries; link sample has a separate bounded ceiling"]
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(output),"registry":result["registry"],
        "evaluation":result["evaluation"],"sources":[{k:d[k] for k in ("source","status","reason","received","requests","cache_hits")}
                                                   for d in first.diagnostics]},indent=2))
    bind.dispose()
    return 0 if len(inspected) >= 50 else 1


if __name__ == "__main__":
    raise SystemExit(main())
