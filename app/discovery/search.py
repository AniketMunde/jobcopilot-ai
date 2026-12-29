"""Network-free catalog search and explicit lightweight candidate selection."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import timedelta
import json
import re
from time import perf_counter

from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session

from app.discovery.catalog import CatalogJob, SearchDocument, EmployerRecord
from app.discovery.models import DiscoveryOptions
from app.discovery.query import aliases, parse_query, matches, contains
from app.utils import datetime_utils as dates


class CatalogResults(list):
    def __init__(self,jobs,statistics):
        super().__init__(jobs)
        self.statistics = statistics


def text_group(phrase):
    return or_(*(func.instr(SearchDocument.text_folded,
        re.sub(r"[\s-]+", " ",value.casefold())) > 0 for value in aliases(phrase)))


def select_candidates(jobs,query,options,limit):
    """Title phrase evidence, then employer round-robin within evidence tiers. No fit-score changes."""
    groups = [[role] for role in options.role_phrases] if options.role_phrases else parse_query(query)
    phrases = [phrase for group in groups for phrase in group]
    tiers = defaultdict(lambda: defaultdict(deque))
    for job in sorted(jobs,key=lambda j:j.id):
        evidence = sum(contains(job.title,phrase) for phrase in phrases)
        tiers[evidence][job.employer_id or job.company.casefold()].append(job)
    selected = []
    for tier in sorted(tiers,reverse=True):
        employers = tiers[tier]
        while any(employers.values()) and len(selected) < limit:
            for employer in sorted(employers):
                if employers[employer] and len(selected) < limit:
                    selected.append(employers[employer].popleft())
    return selected


def search_catalog(catalog,query,locations,hours,limit,options=None,experience_filter="Any"):
    options = DiscoveryOptions.model_validate(options or {})
    if options.source_scope in {"free","both"}:
        options = options.model_copy(update={"official_only":False})
    groups = [[role] for role in options.role_phrases] if options.role_phrases else parse_query(query)
    started = perf_counter()
    with Session(catalog.bind) as db:
        statement = select(CatalogJob).join(SearchDocument,SearchDocument.job_id == CatalogJob.id)
        statement = statement.where(SearchDocument.status != "closed")
        if groups:
            statement = statement.where(or_(*(and_(*(text_group(p) for p in group)) for group in groups)))
        for skill in options.required_skills:
            statement = statement.where(text_group(skill))
        if options.employer_ids:
            statement = statement.where(SearchDocument.employer_id.in_(options.employer_ids))
        if options.providers:
            statement = statement.where(SearchDocument.provider.in_(options.providers))
        if options.source_scope == "free":
            statement = statement.where(SearchDocument.provider.in_(options.free_sources))
        elif options.source_scope == "both":
            statement = statement.where(or_(SearchDocument.provider.not_in(["arbeitnow","remotive","jobicy","wwr"]),
                SearchDocument.provider.in_(options.free_sources)))
        elif options.source_scope == "official" and options.official_only:
            statement = statement.where(SearchDocument.provider.not_in(["arbeitnow","remotive","jobicy","wwr"]))
        if options.industries:
            industry_ids = [r.id for r in db.scalars(select(EmployerRecord))
                if json.loads(r.payload_json).get("industry", "").casefold()
                in {value.casefold() for value in options.industries}]
            statement = statement.where(SearchDocument.employer_id.in_(industry_ids))
        before_window = db.scalar(select(func.count()).select_from(statement.subquery()))
        missing_original = db.scalar(select(func.count()).select_from(
            statement.where(SearchDocument.original_published.is_(None)).subquery()))
        if options.freshness_mode != "available":
            column = {"verified_publication":SearchDocument.original_published,
                "last_published":SearchDocument.last_published,"new_to_system":SearchDocument.first_seen}[options.freshness_mode]
            now = dates.utc_now()
            statement = statement.where(column >= now-timedelta(hours=hours),column <= now)
        coarse_count = db.scalar(select(func.count()).select_from(statement.subquery()))
        # Stable scan bound is explicit. No claim of exhaustive matching above it.
        rows = list(db.scalars(statement.order_by(CatalogJob.id).limit(options.considered_limit)))
        postings = catalog._postings(db,rows)
        total = db.scalar(select(func.count()).select_from(CatalogJob))
    eligible = []
    location_eligible = freshness_eligible = 0
    from app.services.experience_filter import allowed_by_experience_filter
    from app.services.job_parser import extract_requirements
    available = options.model_copy(update={"freshness_mode":"available"})
    for row in rows:
        job = postings[row.id]
        if matches(job,query,locations,hours,available):
            location_eligible += 1
        if not matches(job,query,locations,hours,options):
            continue
        freshness_eligible += 1
        if experience_filter != "Any" and not allowed_by_experience_filter(job,extract_requirements(job),experience_filter):
            continue
        eligible.append(job)
    selection_start = perf_counter()
    selected = select_candidates(eligible,query,options,min(limit,options.scored_limit))
    stats = {"catalog_total":total,"coarse_matches":coarse_count,"considered":len(rows),
        "query_source_candidates_before_window":before_window,"missing_original_dates_before_window":missing_original,
        "location_eligible":location_eligible,"freshness_eligible":freshness_eligible,
        "unique_filtered":len(eligible),"selected_for_ranking":len(selected),"displayed":len(selected),
        "catalog_search_ms":round((perf_counter()-started)*1000),
        "candidate_selection_ms":round((perf_counter()-selection_start)*1000),
        "partial":coarse_count > len(rows) or len(eligible) > len(selected),
        "considered_limit":options.considered_limit,"scored_limit":options.scored_limit,
        "empty_reason":("no_catalog_records" if not total else "no_query_or_source_candidates" if not before_window
            else "missing_original_publication_dates" if options.freshness_mode == "verified_publication" and before_window == missing_original
            else "no_publication_in_time_window" if options.freshness_mode != "available" and not coarse_count
            else "no_eligible_filter_matches" if not eligible else "")}
    return CatalogResults(selected,stats)
