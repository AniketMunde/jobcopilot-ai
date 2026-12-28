"""Opt-in single bounded sync, realistic catalog scenarios and attributed public-metadata audit."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from sqlalchemy import create_engine
from app.core.config import get_settings
from app.discovery.catalog import Catalog
from app.discovery.engine import discover_jobs
from app.discovery.models import DiscoveryOptions
from app.discovery.registry import load_registry
from app.discovery.eligibility import explicit_countries
from app.discovery.query import remote_region
from app.discovery.identity import identity_reason
from app.utils.datetime_utils import parse_datetime
from unittest.mock import patch
from scripts.validate_live import check_links


SCENARIOS = [
    ("A","Machine Learning Engineer OR AI Engineer OR Applied AI Engineer",["Germany"],24,"verified_publication",{}),
    ("B","Data Scientist OR Data Engineer OR Analytics Engineer",["Germany","Austria","Switzerland","Netherlands"],168,"verified_publication",{}),
    ("C7","Research Scientist OR Research Engineer OR PhD",["Germany","Europe"],168,"verified_publication",{}),
    ("C30","Research Scientist OR Research Engineer OR PhD",["Germany","Europe"],720,"verified_publication",{}),
    ("D","Robotics Engineer OR Embedded Systems Engineer OR Computer Vision Engineer",["Germany"],24,"available",{}),
    ("E","Werkstudent OR Praktikum OR Graduate",["Germany"],168,"verified_publication",{}),
    ("F","Machine Learning Engineer OR Software Engineer",[],72,"verified_publication",{"remote_scope":"europe","workplace_types":["remote"]}),
    ("G","*",[],24,"available",{}),
]


def stratify(jobs,count):
    providers = defaultdict(lambda:defaultdict(deque))
    for job in sorted(jobs,key=lambda j:(j.location,j.workplace_type or "",j.title,j.id)):
        providers[job.source][job.employer_id or job.company].append(job)
    selected = []
    employer_positions = Counter()
    while len(selected)<count and any(any(group.values()) for group in providers.values()):
        for provider in sorted(providers):
            available = [key for key,group in providers[provider].items() if group]
            if not available or len(selected)>=count:
                continue
            company = available[employer_positions[provider]%len(available)]
            employer_positions[provider] += 1
            selected.append(providers[provider][company].popleft())
    return selected


def metadata(job):
    keys = ["id","provider_job_id","employer_id","source","company","title","location","workplace_type",
        "remote_eligibility","employment_type","original_published_at","last_published_at","source_updated_at",
        "first_seen_at","last_seen_at","last_verified_at","listing_status","application_url","original_url",
        "source_classification","employer_verified","timestamp_provenance"]
    data = job.model_dump(mode="json")
    return {**{key:data[key] for key in keys},"explicit_country_evidence":sorted(explicit_countries(job)),
        "remote_region":remote_region(job),"description_available":bool(job.description.strip())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live",action="store_true")
    mode.add_argument("--catalog-only",action="store_true")
    parser.add_argument("--max-requests",type=int,default=100)
    parser.add_argument("--retrieval-limit",type=int,default=5000)
    parser.add_argument("--links",type=int,default=30)
    parser.add_argument("--as-of",help="Explicit UTC evaluation clock for reproducible catalog-only scenarios")
    parser.add_argument("--output",default="app/data/phase2b_evaluation/live_results.json")
    args = parser.parse_args()
    if not 0<=args.links<=40:
        parser.error("--links must be 0..40")
    root = Path("app/data/phase2b_evaluation/live")
    root.mkdir(parents=True,exist_ok=True)
    bind = create_engine("sqlite:///"+(root/"catalog.db").as_posix(),connect_args={"check_same_thread":False})
    catalog = Catalog(bind)
    registry = load_registry()
    get_settings().discovery_cache_dir = str(root/"source_cache")
    options = DiscoveryOptions(action="sync",source_scope="both",official_only=False,include_aggregators=True,
        free_sources=["arbeitnow","remotive","jobicy","wwr"],freshness_mode="available",
        retrieval_limit=args.retrieval_limit,per_board_limit=2000,max_source_fraction=1,
        max_requests=args.max_requests,max_pages=5,timeout_seconds=8,deadline_seconds=120,
        considered_limit=20000,scored_limit=2000)
    started = time.perf_counter()
    if args.live:
        synchronized = discover_jobs("*",[],24,0,options,registry=registry,catalog=catalog)
        diagnostics,stats = synchronized.diagnostics,synchronized.statistics
    else:
        diagnostics = [d.model_dump(mode="json") for d in catalog.source_health()]
        stats = {"requests":0,"network_refresh":False}
    sync_elapsed = time.perf_counter()-started
    jobs = catalog.list_jobs(20000)
    reports = []
    reference = parse_datetime(args.as_of) if args.as_of else datetime.now(timezone.utc)
    if reference is None:
        parser.error("--as-of must be an ISO/RFC timestamp")
    with patch("app.utils.datetime_utils.utc_now",lambda:reference):
        for name,query,locations,hours,freshness,extra in SCENARIOS:
            selected_options = options.model_copy(update={"action":"catalog_only","freshness_mode":freshness,**extra})
            start = time.perf_counter()
            result = catalog.search(query,locations,hours,2000,selected_options)
            # A separate available-mode pass provides an independent location-eligible denominator.
            available = catalog.search(query,locations,hours,2000,selected_options.model_copy(update={"freshness_mode":"available"}))
            reports.append({"scenario":name,"query":query,"locations":locations,"hours":hours,"freshness_mode":freshness,
                "filters":extra,"configuration":selected_options.model_dump(mode="json"),"statistics":result.statistics,
                "location_eligible_available_mode":available.statistics["unique_filtered"],
                "elapsed_seconds_including_comparison":round(time.perf_counter()-start,6),
                "employer_distribution_selected":dict(Counter(j.employer_id or j.company for j in result)),
                "provider_distribution_selected":dict(Counter(j.source for j in result)),
                "original_dates_selected":sum(j.original_published_at is not None for j in result),
                "selected_job_ids":[j.id for j in result]})
    sample = stratify(jobs,100)
    official = [job for job in jobs if job.employer_verified and job.employer_id]
    link_sample = check_links(official,registry,args.links) if args.live else []
    pairs = [{"left":a.id,"right":b.id,"reason":reason} for i,a in enumerate(sample) for b in sample[i+1:]
        if (reason:=identity_reason(a,b))]
    attempted = [d for d in diagnostics if d["requests"]>0]
    report = {"checked_at":datetime.now(timezone.utc).isoformat(),"synthetic":False,"cv_used":False,"submissions":0,"scenario_reference_utc":reference.isoformat(),
        "employers_configured":len(registry),"employers_enabled":sum(e.enabled for e in registry),
        "enabled_boards":[{"id":e.id,"provider":e.provider,"board_id":e.board_id,"industry":e.industry} for e in registry if e.enabled],
        "sync_configuration":options.model_dump(mode="json"),"sync_statistics":stats,
        "sync_elapsed_seconds":round(sync_elapsed,6),"source_diagnostics":diagnostics,
        "source_outcomes":dict(Counter(d["status"] for d in diagnostics)),"sources_attempted":len(attempted),
        "attempted_sources_successful_or_empty":sum(d["status"] in {"successful","empty"} for d in attempted),
        "catalog_unique_nonclosed":len(jobs),"provider_distribution":dict(Counter(j.source for j in jobs)),
        "employer_distribution":dict(Counter(j.employer_id or j.company for j in jobs)),
        "explicit_country_distribution":dict(Counter(code for j in jobs for code in explicit_countries(j))),
        "timestamp_completeness":{"original":sum(j.original_published_at is not None for j in jobs),
            "last_source_publication":sum(j.last_published_at is not None for j in jobs),"denominator":len(jobs)},
        "scenarios":reports,"inspected_metadata":[metadata(j) for j in sample],
        "metadata_sample_size":len(sample),"metadata_sample_provider_distribution":dict(Counter(j.source for j in sample)),
        "potential_duplicate_pairs_under_implemented_identity":pairs,
        "link_sample":link_sample,"link_readability_verified":sum(x["status"]=="verified_200_with_title" for x in link_sample),
        "limitations":["Metadata audit is deterministic programmatic inspection, not independent human relevance labels",
            "Literal page-title/employer/location presence is weaker than semantic verification or application acceptance",
            "Zero scenario results are valid; source budgets and missing dates constrain coverage",
            "Jobicy/WWR/feed publication is not assumed to be employer-original publication",
            "No copyrighted descriptions, recruiter contacts, private inputs or credentials in this evidence",
            "Only one bounded sync is performed; catalog-only reruns make no source or link requests"]}
    output = Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(output),"enabled":report["employers_enabled"],"jobs":len(jobs),
        "sources":report["provider_distribution"],"sync":stats,
        "scenarios":{r["scenario"]:r["statistics"]["unique_filtered"] for r in reports},
        "metadata_sample":len(sample),"links_checked":len(link_sample),"links_readable":report["link_readability_verified"]},indent=2))
    bind.dispose()
    return 1 if args.live and not jobs and not any(d["status"] in {"successful","empty"} for d in diagnostics) else 0


if __name__ == "__main__":
    raise SystemExit(main())
