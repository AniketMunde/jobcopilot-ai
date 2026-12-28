"""Additive, local-only SQLite catalog. CV data never enters this interface."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import json
from uuid import uuid4
from collections import defaultdict

from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, UniqueConstraint, select, inspect, or_, insert, Index
from sqlalchemy.orm import Mapped, mapped_column, Session

from app.core.database import Base, engine as default_engine
from app.discovery.identity import identity_reason, identity_keys
from app.models.schemas import JobPosting
from app.utils.datetime_utils import ensure_aware_utc
from app.utils import datetime_utils as dates


class CatalogVersion(Base):
    __tablename__ = "catalog_schema_versions"
    version: Mapped[int] = mapped_column(Integer, primary_key=True)


class EmployerRecord(Base):
    __tablename__ = "catalog_employers"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    payload_json: Mapped[str] = mapped_column(Text)


class CatalogJob(Base):
    __tablename__ = "catalog_jobs"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    employer_id: Mapped[str | None] = mapped_column(String(100), index=True)
    payload_json: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    first_seen: Mapped[object] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[object] = mapped_column(DateTime(timezone=True))
    last_verified: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="unknown")
    missing_count: Mapped[int] = mapped_column(Integer, default=0)
    missing_since: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Observation(Base):
    __tablename__ = "job_source_observations"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("catalog_jobs.id"), index=True)
    source_key: Mapped[str] = mapped_column(String(200), index=True)
    provider: Mapped[str] = mapped_column(String(60))
    external_id: Mapped[str | None] = mapped_column(String(300))
    payload_json: Mapped[str] = mapped_column(Text)
    first_seen: Mapped[object] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[object] = mapped_column(DateTime(timezone=True))


class SearchDocument(Base):
    __tablename__ = "catalog_search_documents"
    __table_args__ = (Index("ix_catalog_search_status_publication", "status", "original_published"),
                     Index("ix_catalog_search_employer_provider", "employer_id", "provider"))
    job_id: Mapped[str] = mapped_column(ForeignKey("catalog_jobs.id"), primary_key=True)
    employer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    provider: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(30))
    text_folded: Mapped[str] = mapped_column(Text)
    original_published: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_published: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_seen: Mapped[object] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64))


def search_document(row):
    import re
    payload = json.loads(row.payload_json)
    return dict(job_id=row.id,employer_id=row.employer_id,provider=payload.get("source", ""),
        status=row.status,text_folded=re.sub(r"[\s-]+", " ",
            (payload["title"]+" "+payload.get("description", "")).casefold()),
        original_published=dates.parse_datetime(payload.get("original_published_at")),
        last_published=dates.parse_datetime(payload.get("last_published_at")),
        first_seen=row.first_seen,content_hash=row.content_hash)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    statistics_json: Mapped[str] = mapped_column(Text, default="{}")


class SourceRun(Base):
    __tablename__ = "source_run_results"
    __table_args__ = (UniqueConstraint("run_id", "source_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("discovery_runs.id"), index=True)
    source_key: Mapped[str] = mapped_column(String(200))
    diagnostic_json: Mapped[str] = mapped_column(Text)


class JobVersion(Base):
    __tablename__ = "job_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("catalog_jobs.id"), index=True)
    observed_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64))
    payload_json: Mapped[str] = mapped_column(Text)


TABLES = [CatalogVersion.__table__, EmployerRecord.__table__, CatalogJob.__table__, Observation.__table__,
          DiscoveryRun.__table__, SourceRun.__table__, JobVersion.__table__, SearchDocument.__table__]


def migrate(bind=default_engine):
    # No ALTER/DROP or tracker rewrite. Reject unknown future schemas.
    if inspect(bind).has_table(CatalogVersion.__tablename__):
        with Session(bind) as db:
            if any(v > 1 for v in db.scalars(select(CatalogVersion.version))):
                raise ValueError("Catalog schema is newer than this application")
    Base.metadata.create_all(bind, tables=TABLES)
    with Session(bind) as db:
        if db.get(CatalogVersion, 1) is None:
            db.add(CatalogVersion(version=1))
            db.commit()
    # Auxiliary index table is additive; schema v1 and legacy tracker rows are unchanged.
    with Session(bind) as db:
        missing = select(CatalogJob).outerjoin(SearchDocument,SearchDocument.job_id == CatalogJob.id).where(
            or_(SearchDocument.job_id.is_(None),SearchDocument.content_hash != CatalogJob.content_hash))
        while True:
            rows = list(db.scalars(missing.limit(500)))
            if not rows:
                break
            existing = {d.job_id:d for d in db.scalars(select(SearchDocument).where(
                SearchDocument.job_id.in_([r.id for r in rows])))}
            new_documents = []
            for row in rows:
                document = search_document(row)
                current = existing.get(row.id)
                if current is None:
                    new_documents.append(document)
                else:
                    for key,value in document.items():
                        setattr(current,key,value)
            if new_documents:
                db.execute(insert(SearchDocument),new_documents)
            db.flush()
        db.commit()


def _chunks(values, size):
    for offset in range(0,len(values),size):
        yield values[offset:offset+size]


def observation_key(job):
    value = f"{job.source}|{job.employer_id or ''}|{job.provider_job_id or job.canonical_url or job.url}"
    return hashlib.sha256(value.encode()).hexdigest()


def content_hash(job):
    payload = job.model_dump(mode="json", exclude={"id", "first_seen_at", "last_seen_at", "last_verified_at",
        "source_observations", "listing_status"})
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Catalog:
    def __init__(self, bind=default_engine):
        self.bind = bind
        migrate(bind)

    def start_run(self, employers):
        identifier = "run_" + uuid4().hex
        with Session(self.bind) as db:
            db.add(DiscoveryRun(id=identifier, started_at=dates.utc_now(), statistics_json="{}"))
            for employer in employers:
                row = db.get(EmployerRecord, employer.id)
                if row is None:
                    db.add(EmployerRecord(id=employer.id, payload_json=employer.model_dump_json()))
                else:
                    row.payload_json = employer.model_dump_json()
            db.commit()
        return identifier

    def ingest(self, run_id, batch, employer=None):
        diagnostic = batch.diagnostic
        now = dates.utc_now()
        observed = diagnostic.fetched_at or now
        ids = []
        new_count = duplicates = changes = 0
        jobs = [JobPosting.model_validate(raw) for raw in batch.jobs]
        employer_ids = {job.employer_id for job in jobs} | {diagnostic.employer_id}
        with Session(self.bind, autoflush=False) as db:
            candidates = list(db.scalars(select(CatalogJob).where(or_(
                CatalogJob.employer_id.in_([value for value in employer_ids if value is not None]),
                CatalogJob.employer_id.is_(None) if None in employer_ids else False))))
            by_id = {row.id: row for row in candidates}
            keys = [observation_key(job) for job in jobs]
            observations = {}
            for offset in range(0, len(keys), 500):
                observations.update((o.key, o) for o in db.scalars(
                    select(Observation).where(Observation.key.in_(keys[offset:offset+500]))))
            parsed = {}
            index = None
            versions = []
            seen_ids = set()
            dirty = {}
            for job, key in zip(jobs, keys):
                observation = observations.get(key)
                row = by_id.get(observation.job_id if observation else job.id)
                if row is None:
                    if index is None:
                        index = defaultdict(set)
                        for candidate in candidates:
                            parsed[candidate.id] = JobPosting.model_validate_json(candidate.payload_json)
                            for identity in identity_keys(parsed[candidate.id]):
                                index[identity].add(candidate.id)
                    possible = set().union(*(index[key] for key in identity_keys(job)))
                    row = next((by_id[identifier] for identifier in sorted(possible)
                                if identity_reason(parsed[identifier], job)), None)
                    if row is not None:
                        duplicates += 1
                elif row.id in seen_ids:
                    duplicates += 1
                is_new = row is None
                if is_new:
                    row = CatalogJob(id=job.id, employer_id=job.employer_id, payload_json=job.model_dump_json(),
                        content_hash="", first_seen=now, last_seen=observed, last_verified=None,
                        status=job.listing_status, missing_count=0)
                    db.add(row)
                    candidates.append(row)
                    by_id[row.id] = row
                    new_count += 1
                previous_hash,previous_status = row.content_hash,row.status
                job_json = job.model_dump_json()
                preferred = parsed.get(row.id) or (job if row.payload_json == job_json else
                    JobPosting.model_validate_json(row.payload_json))
                # Aggregator observations never overwrite a verified employer listing.
                if is_new or job.employer_verified or not preferred.employer_verified:
                    canonical = job if row.id == job.id else job.model_copy(update={"id": row.id})
                    serialized = job_json if row.id == job.id else canonical.model_dump_json()
                    digest = row.content_hash if not is_new and serialized == row.payload_json else content_hash(canonical)
                    if digest != row.content_hash:
                        if not is_new:
                            changes += 1
                        versions.append(dict(job_id=row.id, observed_at=now, content_hash=digest,
                                             payload_json=serialized))
                        row.content_hash = digest
                    if row.payload_json != serialized:
                        row.payload_json = serialized
                    if index is not None:
                        parsed[row.id] = canonical
                        for identity in identity_keys(canonical):
                            index[identity].add(row.id)
                if ensure_aware_utc(observed) > ensure_aware_utc(row.last_seen):
                    row.last_seen = observed
                if (not diagnostic.from_cache and (job.employer_verified or not preferred.employer_verified)
                        and (row.last_verified is None or ensure_aware_utc(observed) >= ensure_aware_utc(row.last_verified))):
                    if row.last_verified is None or ensure_aware_utc(observed) > ensure_aware_utc(row.last_verified):
                        row.last_verified = observed
                    row.status = "active" if job.source_classification == "official" else job.listing_status
                    row.missing_count = 0
                    row.missing_since = None
                if observation is None:
                    observation = Observation(key=key, job_id=row.id, source_key=diagnostic.source, provider=job.source,
                        external_id=job.provider_job_id, payload_json=job_json, first_seen=now, last_seen=observed)
                    db.add(observation)
                    observations[key] = observation
                else:
                    if observation.payload_json != job_json:
                        observation.payload_json = job_json
                    if ensure_aware_utc(observed) > ensure_aware_utc(observation.last_seen):
                        observation.last_seen = observed
                if is_new or previous_hash != row.content_hash or previous_status != row.status:
                    dirty[row.id] = row
                ids.append(row.id)
                seen_ids.add(row.id)
            db.flush()
            if versions:
                db.execute(insert(JobVersion), versions)
            # Only a complete, successful, uncached board can support absence evidence.
            if (diagnostic.complete and not diagnostic.from_cache
                    and diagnostic.status in {"successful", "empty"} and employer is not None):
                seen = set(ids)
                source_ids = set(db.scalars(select(Observation.job_id).where(Observation.source_key == diagnostic.source)))
                for identifier in source_ids - seen:
                    row = db.get(CatalogJob, identifier)
                    last_verified = ensure_aware_utc(row.last_verified)
                    if last_verified and ensure_aware_utc(observed) <= last_verified:
                        continue
                    # A second official source still listing the canonical job prevents closure.
                    others = db.scalars(select(Observation).where(Observation.job_id == identifier,
                                                                 Observation.source_key != diagnostic.source))
                    if any(JobPosting.model_validate_json(o.payload_json).employer_verified
                           and ensure_aware_utc(o.last_seen) >= ensure_aware_utc(observed) for o in others):
                        continue
                    row.missing_count += 1
                    if row.missing_since is None:
                        row.missing_since = observed
                    row.status = "possibly_stale"
                    if (employer.closure_policy == "two_complete_snapshots" and row.missing_count >= 2
                            and ensure_aware_utc(observed) - ensure_aware_utc(row.missing_since) >= timedelta(hours=24)):
                        row.status = "closed"
                    row.last_verified = observed
                    dirty[row.id] = row
            # One batched index lookup/update in the same transaction as the catalog changes.
            indexed = {}
            for identifiers in _chunks(list(dirty),500):
                indexed.update((d.job_id,d) for d in db.scalars(select(SearchDocument).where(
                    SearchDocument.job_id.in_(identifiers))))
            for row in dirty.values():
                current = indexed.get(row.id)
                if current is None:
                    db.add(SearchDocument(**search_document(row)))
                elif current.content_hash != row.content_hash or current.status != row.status:
                    for key,value in search_document(row).items():
                        setattr(current,key,value)
            db.add(SourceRun(run_id=run_id, source_key=diagnostic.source,
                             diagnostic_json=diagnostic.model_dump_json()))
            db.commit()
        return {"ids": list(dict.fromkeys(ids)), "new": new_count, "duplicates": duplicates, "changes": changes}

    def finish_run(self, identifier, statistics, diagnostics=()):
        with Session(self.bind) as db:
            row = db.get(DiscoveryRun, identifier)
            row.completed_at = dates.utc_now()
            row.statistics_json = json.dumps(statistics)
            for diagnostic in diagnostics:
                result = db.scalar(select(SourceRun).where(SourceRun.run_id == identifier,
                                                          SourceRun.source_key == diagnostic.source))
                if result:
                    result.diagnostic_json = diagnostic.model_dump_json()
            db.commit()

    def get(self, identifier):
        with Session(self.bind) as db:
            row = db.get(CatalogJob, identifier)
            if row is None:
                # Callers use the canonical IDs returned by discovery, not secondary source IDs.
                return None
            return self._posting(db, row)

    def get_many(self, identifiers):
        with Session(self.bind) as db:
            rows = db.scalars(select(CatalogJob).where(CatalogJob.id.in_(identifiers)))
            values = self._postings(db, list(rows))
            return [values[i] for i in identifiers if i in values]

    @classmethod
    def _postings(cls, db, rows):
        grouped = defaultdict(list)
        identifiers = [row.id for row in rows]
        for offset in range(0, len(identifiers), 500):
            for observation in db.scalars(select(Observation).where(
                    Observation.job_id.in_(identifiers[offset:offset+500]))):
                grouped[observation.job_id].append(observation)
        return {row.id: cls._posting(db, row, grouped[row.id]) for row in rows}

    @staticmethod
    def _posting(db, row, observations=None):
        job = JobPosting.model_validate_json(row.payload_json)
        from app.utils.job_filters import validated_url
        observations = [{"provider": o.provider, "external_id": o.external_id,
                         "source": o.source_key, "listing_url": validated_url(json.loads(o.payload_json).get("original_url", "")),
                         "last_seen_at": ensure_aware_utc(o.last_seen).isoformat()}
                        for o in (observations if observations is not None else db.scalars(
                            select(Observation).where(Observation.job_id == row.id)))]
        return job.model_copy(update={"id": row.id, "first_seen_at": ensure_aware_utc(row.first_seen),
            "last_seen_at": ensure_aware_utc(row.last_seen), "last_verified_at": ensure_aware_utc(row.last_verified),
            "listing_status": row.status, "source_observations": observations})

    def latest_runs(self, limit=10):
        with Session(self.bind) as db:
            rows = db.scalars(select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(limit))
            return [{"id": r.id, "started_at": ensure_aware_utc(r.started_at),
                     "completed_at": ensure_aware_utc(r.completed_at), "statistics": json.loads(r.statistics_json)} for r in rows]

    def source_health(self):
        with Session(self.bind) as db:
            from sqlalchemy import func
            latest_ids = select(func.max(SourceRun.id)).group_by(SourceRun.source_key)
            rows = db.scalars(select(SourceRun).where(SourceRun.id.in_(latest_ids)))
            latest = {}
            from app.discovery.models import SourceResult
            for row in rows:
                if row.source_key not in latest:
                    latest[row.source_key] = SourceResult.model_validate_json(row.diagnostic_json)
            return list(latest.values())

    def list_jobs(self, limit=100, employer_id=None, include_closed=False):
        with Session(self.bind) as db:
            statement = select(CatalogJob).order_by(CatalogJob.last_seen.desc(), CatalogJob.id).limit(limit)
            if employer_id:
                statement = statement.where(CatalogJob.employer_id == employer_id)
            if not include_closed:
                statement = statement.where(CatalogJob.status != "closed")
            rows = list(db.scalars(statement))
            values = self._postings(db, rows)
            return [values[row.id] for row in rows]

    def search(self, query, locations, hours, limit, options=None, experience_filter="Any"):
        from app.discovery.search import search_catalog
        return search_catalog(self, query, locations, hours, limit, options, experience_filter)
