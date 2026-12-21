"""Additive, local-only SQLite catalog. CV data never enters this interface."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import json
from uuid import uuid4
from collections import defaultdict

from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, UniqueConstraint, select, inspect, or_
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
          DiscoveryRun.__table__, SourceRun.__table__, JobVersion.__table__]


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
        with Session(self.bind) as db:
            candidates = list(db.scalars(select(CatalogJob).where(or_(
                CatalogJob.employer_id.in_([value for value in employer_ids if value is not None]),
                CatalogJob.employer_id.is_(None) if None in employer_ids else False))))
            by_id = {row.id: row for row in candidates}
            parsed = {row.id: JobPosting.model_validate_json(row.payload_json) for row in candidates}
            index = defaultdict(set)
            for identifier, candidate in parsed.items():
                for identity in identity_keys(candidate):
                    index[identity].add(identifier)
            for job in jobs:
                key = observation_key(job)
                observation = db.get(Observation, key)
                row = db.get(CatalogJob, observation.job_id) if observation else db.get(CatalogJob, job.id)
                if row is None:
                    possible = set().union(*(index[key] for key in identity_keys(job)))
                    row = next((by_id[identifier] for identifier in sorted(possible)
                                if identity_reason(parsed[identifier], job)), None)
                    if row is not None:
                        duplicates += 1
                elif row.id in ids:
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
                preferred = parsed.get(row.id) or job
                # Aggregator observations never overwrite a verified employer listing.
                if is_new or job.employer_verified or not preferred.employer_verified:
                    canonical = job.model_copy(update={"id": row.id})
                    digest = content_hash(canonical)
                    if digest != row.content_hash:
                        if not is_new:
                            changes += 1
                        db.add(JobVersion(job_id=row.id, observed_at=now, content_hash=digest,
                                          payload_json=canonical.model_dump_json()))
                        row.content_hash = digest
                    row.payload_json = canonical.model_dump_json()
                    parsed[row.id] = canonical
                    for identity in identity_keys(canonical):
                        index[identity].add(row.id)
                row.last_seen = max(ensure_aware_utc(row.last_seen), ensure_aware_utc(observed))
                if not diagnostic.from_cache and (job.employer_verified or not preferred.employer_verified):
                    row.last_verified = observed
                    row.status = "active" if job.source_classification == "official" else job.listing_status
                    row.missing_count = 0
                    row.missing_since = None
                if observation is None:
                    db.add(Observation(key=key, job_id=row.id, source_key=diagnostic.source, provider=job.source,
                        external_id=job.provider_job_id, payload_json=job.model_dump_json(), first_seen=now, last_seen=observed))
                else:
                    observation.payload_json = job.model_dump_json()
                    observation.last_seen = observed
                ids.append(row.id)
                db.flush()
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
            values = {row.id: self._posting(db, row) for row in rows}
            return [values[i] for i in identifiers if i in values]

    @staticmethod
    def _posting(db, row):
        job = JobPosting.model_validate_json(row.payload_json)
        observations = [{"provider": o.provider, "external_id": o.external_id,
                         "source": o.source_key, "listing_url": JobPosting.model_validate_json(o.payload_json).original_url,
                         "last_seen_at": ensure_aware_utc(o.last_seen).isoformat()}
                        for o in db.scalars(select(Observation).where(Observation.job_id == row.id))]
        return job.model_copy(update={"id": row.id, "first_seen_at": ensure_aware_utc(row.first_seen),
            "last_seen_at": ensure_aware_utc(row.last_seen), "last_verified_at": ensure_aware_utc(row.last_verified),
            "listing_status": row.status, "source_observations": observations})

    def latest_runs(self, limit=10):
        with Session(self.bind) as db:
            rows = db.scalars(select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(limit))
            return [{"id": r.id, "started_at": ensure_aware_utc(r.started_at),
                     "completed_at": ensure_aware_utc(r.completed_at), "statistics": json.loads(r.statistics_json)} for r in rows]

    def list_jobs(self, limit=100, employer_id=None, include_closed=False):
        with Session(self.bind) as db:
            statement = select(CatalogJob).order_by(CatalogJob.last_seen.desc(), CatalogJob.id).limit(limit)
            if employer_id:
                statement = statement.where(CatalogJob.employer_id == employer_id)
            if not include_closed:
                statement = statement.where(CatalogJob.status != "closed")
            return [self._posting(db, row) for row in db.scalars(statement)]
