"""Bounded employer-first discovery, independent of CV parsing or model inference."""
from __future__ import annotations

from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, wait
from time import perf_counter
import re
from app.core.config import get_settings
from app.discovery.ats import OfficialConnector, parse_posting, cheap_text
from app.discovery.aggregators import PublicFeedConnector
from app.discovery.catalog import Catalog
from app.discovery.http import PublicClient, RequestBudget
from app.discovery.models import DiscoveryOptions, SourceResult, BoardBatch
from app.discovery.query import matches, parse_query, aliases
from app.discovery.registry import load_registry


class DiscoveryResults(list):
    def __init__(self, jobs, diagnostics, statistics, run_id, coverage):
        super().__init__(jobs)
        self.diagnostics = [d.model_dump(mode="json") for d in diagnostics]
        self.statistics, self.run_id, self.coverage = statistics, run_id, coverage


def jobicy_tag(query, options):
    """Push only a supported keyword superset of the local role predicate.

    Jobicy's unquoted words use AND and comma alternatives use OR. Include
    every local alias; defer complex/punctuation/oversized expressions to the
    local predicate rather than exclude valid candidates before pagination.
    """
    groups = [[role] for role in options.role_phrases] if options.role_phrases else parse_query(query)
    if not groups or any(len(group) != 1 for group in groups):
        return None
    alternatives = list(dict.fromkeys(" ".join(value.replace("-", " ").split())
        for group in groups for value in aliases(group[0])))
    if any(not re.fullmatch(r"[A-Za-z0-9 ]{2,}", value) for value in alternatives):
        return None
    tag = ",".join(alternatives)
    return tag if len(tag) <= 140 else None


def fair_order(connectors):
    groups = defaultdict(deque)
    for connector in connectors:
        provider = connector.employer.provider if isinstance(connector, OfficialConnector) else connector.provider
        groups[provider or "manual"].append(connector)
    ordered = []
    while any(groups.values()):
        for provider in sorted(groups):
            if groups[provider]:
                ordered.append(groups[provider].popleft())
    return ordered


def provider_coverage(employers, diagnostics, options, current_refresh=True):
    return [{"provider":provider,
        "investigated_employers":sum(e.provider==provider for e in employers),
        "enabled_boards":sum(e.enabled and e.provider==provider for e in employers),
        "enabled_feeds":int(provider in options.free_sources and options.include_aggregators and not options.official_only and not options.providers),
        "successful_sources":sum(d.provider==provider and d.status in {"successful","empty"} for d in diagnostics),
        "network_sources_attempted":sum(d.provider==provider and d.requests>0 for d in diagnostics) if current_refresh else 0}
        for provider in ("greenhouse","lever","ashby","arbeitnow","remotive","jobicy","wwr")]


def discover_jobs(query, locations, freshness_hours, max_jobs, options=None, experience_filter="Any", *, registry=None,
                  catalog=None, client_factory=None):
    options = DiscoveryOptions.model_validate(options or {})
    if options.mode != "employer_first":
        raise ValueError("Legacy discovery is available through the analysis workflow")
    parse_query(query)  # Fail before network or catalog writes.
    employers = registry if registry is not None else load_registry()
    catalog = catalog or Catalog()
    settings = get_settings()
    start = perf_counter()
    by_id = {employer.id: employer for employer in employers}
    unknown = set(options.employer_ids) - set(by_id)
    if unknown:
        raise ValueError("Unknown employer ID")
    selected = [employer for employer in employers
                if (employer.id in options.employer_ids if options.employer_ids else employer.enabled)
                and (not options.providers or employer.provider in options.providers)]
    if options.source_scope in {"free", "both"}:
        options = options.model_copy(update={"official_only":False,"include_aggregators":True})
    if options.industries:
        selected = [e for e in selected if e.industry.casefold() in {v.casefold() for v in options.industries}]
    if options.source_scope == "free":
        selected = []
    if options.action == "catalog_only":
        found = catalog.search(query,locations,freshness_hours,max_jobs,options,experience_filter)
        stats = {"retrieved":0,"parsed":0,"accepted_catalog":0,"deduplicated":0,
            "new_to_system":0,"changed":0,"requests":0,"cache_hits":0,"network_refresh":False,
            "health_scope":"last_recorded_sync",
            **found.statistics}
        health = catalog.source_health()
        return DiscoveryResults(list(found),health,stats,"",provider_coverage(employers,health,options,False))
    run_id = catalog.start_run(employers)
    connectors = [OfficialConnector(employer) for employer in selected]
    batches = []
    if "ashby" in options.providers or (not options.employer_ids and not options.providers):
        batches.append(BoardBatch(diagnostic=SourceResult(source="ashby:policy", provider="ashby",
            status="restricted", reason="partner_access_required")))
    if options.include_aggregators and not options.official_only and not options.providers:
        connectors.extend(PublicFeedConnector(provider, employers) for provider in options.free_sources)
    # Legacy credentialed sources are retained, but do not silently bypass Phase 2 access review.
    for provider, keys in {"adzuna": ("adzuna_app_id", "adzuna_app_key"),
                           "jooble": ("jooble_api_key",),
                           "google_cse": ("google_cse_api_key", "google_cse_id")}.items():
        configured = [bool(getattr(settings, key)) for key in keys]
        status = "skipped" if not any(configured) else "configuration_error" if not all(configured) else "disabled"
        batches.append(BoardBatch(diagnostic=SourceResult(source=provider, provider=provider, status=status,
            reason="credentials_not_configured" if not any(configured) else "legacy_explicit_mode_required")))
    batches.append(BoardBatch(diagnostic=SourceResult(source="berlin_startup_jobs", provider="berlin_startup_jobs",
        status="restricted", reason="aggregation_permission_unverified")))
    budget = RequestBudget(options.max_requests, options.deadline_seconds,max_bytes=options.response_budget_mb*1024*1024)
    ordered = fair_order(connectors)
    # Retrieval is resumable: start fairly, then redistribute unused capacity without refetching buffers.
    if len(ordered) > options.retrieval_limit:
        for connector in ordered[options.retrieval_limit:]:
            employer = getattr(connector,"employer",None)
            batches.append(BoardBatch(diagnostic=SourceResult(source=connector.name,
                provider=employer.provider if employer else connector.provider,
                employer_id=employer.id if employer else None,status="skipped",reason="record_budget_exhausted")))
        ordered = ordered[:options.retrieval_limit]
    if options.action != "sync":
        for connector in ordered:
            if isinstance(connector,OfficialConnector):
                def predicate(item,employer=connector.employer):
                    if query.strip() == "*" and not locations and not options.role_phrases and not options.countries and not options.cities and not options.required_skills and not options.categories and options.freshness_mode == "available" and not options.workplace_types and not options.employment_types and options.remote_scope == "any":
                        return True
                    header = parse_posting(employer.provider,item,employer,text_parser=cheap_text)
                    return header is not None and matches(header,query,locations,freshness_hours,
                        options.model_copy(update={"freshness_mode":"available"}) if options.freshness_mode == "new_to_system" else options)
                connector.prefilter = predicate
            elif isinstance(connector,PublicFeedConnector):
                if connector.provider == "jobicy":
                    connector.server_tag = jobicy_tag(query, options)
                def feed_predicate(item,source=connector):
                    preview = source.parse(item,text_parser=cheap_text)
                    return matches(preview,query,locations,freshness_hours,
                        options.model_copy(update={"freshness_mode":"available"}) if options.freshness_mode == "new_to_system" else options)
                connector.prefilter = feed_predicate
    clients, snapshots = {}, {}
    per_source_max = min(options.per_board_limit,max(1,int(options.retrieval_limit*options.max_source_fraction))) if len(ordered)>1 else min(options.per_board_limit,options.retrieval_limit)
    weights = {c:1+getattr(getattr(c,"employer",None),"priority",0) for c in ordered}
    minimum = max(1,min(options.source_minimum,options.retrieval_limit//max(1,len(ordered))))
    extra = max(0,options.retrieval_limit-minimum*len(ordered))
    allocations = {c:min(per_source_max,minimum+int(extra*weights[c]/max(1,sum(weights.values())))) for c in ordered}
    pool = ThreadPoolExecutor(max_workers=options.max_workers,thread_name_prefix="job-discovery")
    pending_connectors = set()
    def fetch(connector,target):
        worker_options = options.model_copy(update={"per_board_limit":target})
        if connector not in clients:
            clients[connector] = (client_factory(budget,worker_options) if client_factory else
                PublicClient(budget,settings.discovery_cache_dir,worker_options))
        client = clients[connector]
        try:
            return connector.fetch(client,worker_options)
        finally:
            if budget.stopped.is_set() or not getattr(connector,"can_resume",False):
                client.session.close()
    try:
        while allocations and budget.seconds_left()>0:
            futures = {pool.submit(fetch,c,target):c for c,target in allocations.items()}
            completed,pending = wait(futures,timeout=budget.seconds_left())
            for future in sorted(completed,key=lambda value:futures[value].name):
                connector = futures[future]
                try:
                    snapshots[connector] = future.result()
                except Exception:
                    employer = getattr(connector,"employer",None)
                    snapshots[connector] = BoardBatch(diagnostic=SourceResult(source=connector.name,
                        provider=employer.provider if employer else connector.provider,
                        employer_id=employer.id if employer else None,status="failed",reason="source_error"))
            for future in pending:
                future.cancel()
                connector = futures[future]
                pending_connectors.add(connector)
                employer = getattr(connector,"employer",None)
                snapshots[connector] = BoardBatch(diagnostic=SourceResult(source=connector.name,
                    provider=employer.provider if employer else connector.provider,
                    employer_id=employer.id if employer else None,status="timeout",reason="global_deadline"))
            remaining = options.retrieval_limit-sum(len(value.jobs) for value in snapshots.values())
            active = [c for c in ordered if c in snapshots and getattr(c,"can_resume",False)
                and snapshots[c].diagnostic.reason == "board_record_budget" and len(snapshots[c].jobs)<per_source_max]
            allocations = {}
            for connector in active:
                if remaining <= 0:
                    break
                share = max(1,int(remaining*weights[connector]/max(1,sum(weights[c] for c in active))))
                used = len(snapshots[connector].jobs)
                growth = min(share,per_source_max-used,remaining)
                allocations[connector] = used+growth
                remaining -= growth
            if pending or not allocations:
                break
        batches.extend(snapshots.values())
        for connector,value in snapshots.items():
            if getattr(connector,"can_resume",False) and len(value.jobs)>=per_source_max:
                value.diagnostic.reason = "source_diversity_cap"
    finally:
        budget.stopped.set()
        pool.shutdown(wait=False,cancel_futures=True)
        for connector,client in clients.items():
            if connector not in pending_connectors:
                client.session.close()

    # Ingest only on the caller thread: late workers can never close/update catalog jobs.
    ids = []
    stats = {"retrieved": sum(batch.diagnostic.received for batch in batches), "parsed": 0, "filtered": 0,
             "deduplicated": 0, "new_to_system": 0, "changed": 0, "displayed": 0}
    diagnostics = []
    canonical_ids = set()
    stats["catalog_ingest_ms"] = 0
    # Official data always resolves before secondary aggregator observations.
    batches.sort(key=lambda batch: (batch.diagnostic.provider in {"arbeitnow", "remotive", "jobicy", "wwr"}, batch.diagnostic.source))
    for batch in batches:
        diagnostic = batch.diagnostic
        ingest_started = perf_counter()
        outcome = catalog.ingest(run_id, batch, by_id.get(diagnostic.employer_id))
        stats["catalog_ingest_ms"] += round((perf_counter()-ingest_started)*1000)
        canonical_ids.update(outcome["ids"])
        stats["parsed"] += len(batch.jobs)
        stats["new_to_system"] += outcome["new"]
        stats["changed"] += outcome["changes"]
        candidates = catalog.get_many(outcome["ids"])
        from app.services.experience_filter import allowed_by_experience_filter
        from app.services.job_parser import extract_requirements
        accepted = [job for job in candidates if matches(job,query,locations,freshness_hours,options)
            and (experience_filter == "Any" or allowed_by_experience_filter(job,extract_requirements(job),experience_filter))]
        diagnostic.accepted = len(accepted)
        diagnostic.rejected += len(candidates) - len(accepted)
        diagnostic.duplicates += outcome["duplicates"]
        stats["filtered"] += len(candidates) - len(accepted)
        ids.extend(job.id for job in accepted)
        diagnostics.append(diagnostic)
    stats["deduplicated"] = stats["parsed"] - len(canonical_ids)
    stats["accepted_catalog"] = len(canonical_ids)
    stats["network_refresh"] = True
    if options.action == "sync":
        jobs = []
        stats["displayed"] = 0
        stats["unique_filtered"] = 0
    else:
        found = catalog.search(query,locations,freshness_hours,max_jobs,options,experience_filter)
        jobs = list(found)
        stats.update(found.statistics)
    stats["elapsed_ms"] = round((perf_counter() - start) * 1000)
    stats["requests"] = sum(diagnostic.requests for diagnostic in diagnostics)
    stats["cache_hits"] = sum(diagnostic.cache_hits for diagnostic in diagnostics)
    for metric in ("network_ms","json_decode_ms","html_parse_ms","normalization_ms"):
        stats[metric] = round(sum(getattr(diagnostic,metric) for diagnostic in diagnostics),2)
    stats["retrieval_partial"] = any(diagnostic.status in {"partial", "timeout", "failed", "rate_limited", "unavailable"}
                           or (diagnostic.employer_id in {employer.id for employer in selected if employer.enabled}
                               and diagnostic.status not in {"successful", "empty"})
                           for diagnostic in diagnostics)
    stats["partial"] = stats.get("partial",False) or stats["retrieval_partial"]
    coverage = provider_coverage(employers,diagnostics,options)
    catalog.finish_run(run_id, stats, diagnostics)
    return DiscoveryResults(jobs, diagnostics, stats, run_id, coverage)
