"""Bounded employer-first discovery, independent of CV parsing or model inference."""
from __future__ import annotations

from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, wait
from time import perf_counter
from app.core.config import get_settings
from app.discovery.ats import OfficialConnector
from app.discovery.aggregators import PublicFeedConnector
from app.discovery.catalog import Catalog
from app.discovery.http import PublicClient, RequestBudget
from app.discovery.models import DiscoveryOptions, SourceResult, BoardBatch
from app.discovery.query import matches, parse_query
from app.discovery.registry import load_registry


class DiscoveryResults(list):
    def __init__(self, jobs, diagnostics, statistics, run_id, coverage):
        super().__init__(jobs)
        self.diagnostics = [d.model_dump(mode="json") for d in diagnostics]
        self.statistics, self.run_id, self.coverage = statistics, run_id, coverage


def fair_order(connectors):
    groups = defaultdict(deque)
    for connector in connectors:
        provider = connector.employer.provider if isinstance(connector, OfficialConnector) else connector.provider
        groups[provider].append(connector)
    ordered = []
    while any(groups.values()):
        for provider in sorted(groups):
            if groups[provider]:
                ordered.append(groups[provider].popleft())
    return ordered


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
    run_id = catalog.start_run(employers)
    connectors = [OfficialConnector(employer) for employer in selected]
    batches = []
    if "ashby" in options.providers or (not options.employer_ids and not options.providers):
        batches.append(BoardBatch(diagnostic=SourceResult(source="ashby:policy", provider="ashby",
            status="restricted", reason="partner_access_required")))
    if options.include_aggregators and not options.official_only:
        connectors.extend(PublicFeedConnector(provider, employers) for provider in ("arbeitnow", "remotive"))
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
    budget = RequestBudget(options.max_requests, options.deadline_seconds)
    ordered = fair_order(connectors)
    # Share the record budget across sources instead of allowing an early board to consume it.
    quota = max(1, options.retrieval_limit // max(1, len(ordered)))
    worker_options = options.model_copy(update={"per_board_limit": min(options.per_board_limit, quota)})
    if len(ordered) > options.retrieval_limit:
        for connector in ordered[options.retrieval_limit:]:
            employer = getattr(connector, "employer", None)
            batches.append(BoardBatch(diagnostic=SourceResult(source=connector.name,
                provider=employer.provider if employer else connector.provider,
                employer_id=employer.id if employer else None, status="skipped", reason="record_budget_exhausted")))
        ordered = ordered[:options.retrieval_limit]

    def fetch(connector):
        client = (client_factory(budget, worker_options) if client_factory
                  else PublicClient(budget, settings.discovery_cache_dir, worker_options))
        try:
            return connector.fetch(client, worker_options)
        finally:
            client.session.close()

    pool = ThreadPoolExecutor(max_workers=options.max_workers, thread_name_prefix="job-discovery")
    futures = {pool.submit(fetch, connector): connector for connector in ordered}
    try:
        completed, pending = wait(futures, timeout=budget.seconds_left())
        for future in sorted(completed, key=lambda value: futures[value].name):
            connector = futures[future]
            try:
                batches.append(future.result())
            except Exception:
                employer = getattr(connector, "employer", None)
                batches.append(BoardBatch(diagnostic=SourceResult(source=connector.name,
                    provider=employer.provider if employer else connector.provider,
                    employer_id=employer.id if employer else None, status="failed", reason="source_error")))
        for future in pending:
            future.cancel()
            connector = futures[future]
            employer = getattr(connector, "employer", None)
            batches.append(BoardBatch(diagnostic=SourceResult(source=connector.name,
                provider=employer.provider if employer else connector.provider,
                employer_id=employer.id if employer else None, status="timeout", reason="global_deadline")))
    finally:
        budget.stopped.set()
        pool.shutdown(wait=False, cancel_futures=True)

    # Ingest only on the caller thread: late workers can never close/update catalog jobs.
    ids = []
    stats = {"retrieved": sum(batch.diagnostic.received for batch in batches), "parsed": 0, "filtered": 0,
             "deduplicated": 0, "new_to_system": 0, "changed": 0, "displayed": 0}
    diagnostics = []
    canonical_ids = set()
    # Official data always resolves before secondary aggregator observations.
    batches.sort(key=lambda batch: (batch.diagnostic.provider in {"arbeitnow", "remotive"}, batch.diagnostic.source))
    for batch in batches:
        diagnostic = batch.diagnostic
        outcome = catalog.ingest(run_id, batch, by_id.get(diagnostic.employer_id))
        canonical_ids.update(outcome["ids"])
        stats["parsed"] += len(batch.jobs)
        stats["new_to_system"] += outcome["new"]
        stats["changed"] += outcome["changes"]
        candidates = catalog.get_many(outcome["ids"])
        from app.services.experience_filter import allowed_by_experience_filter
        from app.services.job_parser import extract_requirements
        accepted = [job for job in candidates if matches(job, query, locations, freshness_hours, options)
                    and allowed_by_experience_filter(job, extract_requirements(job), experience_filter)]
        diagnostic.accepted = len(accepted)
        diagnostic.rejected += len(candidates) - len(accepted)
        diagnostic.duplicates += outcome["duplicates"]
        stats["filtered"] += len(candidates) - len(accepted)
        ids.extend(job.id for job in accepted)
        diagnostics.append(diagnostic)
    unique_ids = list(dict.fromkeys(ids))
    stats["deduplicated"] = stats["parsed"] - len(canonical_ids)
    jobs = catalog.get_many(unique_ids)
    jobs.sort(key=lambda job: (not job.employer_verified,
        -(job.original_published_at.timestamp() if job.original_published_at else 0), job.title.casefold(), job.id))
    jobs = jobs[:max_jobs]
    stats["displayed"] = len(jobs)
    stats["unique_filtered"] = len(unique_ids)
    stats["elapsed_ms"] = round((perf_counter() - start) * 1000)
    stats["requests"] = sum(diagnostic.requests for diagnostic in diagnostics)
    stats["cache_hits"] = sum(diagnostic.cache_hits for diagnostic in diagnostics)
    stats["partial"] = any(diagnostic.status in {"partial", "timeout", "failed", "rate_limited", "unavailable"}
                           or (diagnostic.employer_id in {employer.id for employer in selected if employer.enabled}
                               and diagnostic.status not in {"successful", "empty"})
                           for diagnostic in diagnostics)
    coverage = [{"provider": provider,
        "investigated_employers": sum(employer.provider == provider for employer in employers),
        "enabled_boards": sum(employer.enabled and employer.provider == provider for employer in employers),
        "successful_sources": sum(d.provider == provider and d.status in {"successful", "empty"} for d in diagnostics),
        "network_sources_attempted": sum(d.provider == provider and d.requests > 0 for d in diagnostics)}
        for provider in ("greenhouse", "lever", "ashby")]
    catalog.finish_run(run_id, stats, diagnostics)
    return DiscoveryResults(jobs, diagnostics, stats, run_id, coverage)
