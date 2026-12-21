from datetime import timedelta
from threading import Event
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, text, select
from sqlalchemy.orm import Session

from app.discovery.ats import parse_posting
from app.discovery.catalog import Catalog, CatalogJob, JobVersion, Observation, CatalogVersion
from app.discovery.identity import identity_reason
from app.discovery.models import BoardBatch, DiscoveryOptions, SourceResult
from app.discovery.query import matches, parse_query
from app.discovery.engine import discover_jobs
from app.utils import datetime_utils as dates
from tests.test_phase2_ats import employer, FIXTURES


@pytest.fixture
def catalog(tmp_path):
    bind = create_engine("sqlite:///" + (tmp_path / "catalog.db").as_posix(), connect_args={"check_same_thread":False})
    value = Catalog(bind)
    yield value
    bind.dispose()


def posting(**updates):
    return parse_posting("greenhouse", FIXTURES["greenhouse"]["jobs"][0], employer()).model_copy(update=updates)


def batch(jobs, when=None, **changes):
    return BoardBatch(jobs=jobs, diagnostic=SourceResult(**(dict(source="greenhouse:fixture", provider="greenhouse",
        employer_id="fixture", status="successful" if jobs else "empty", complete=True,
        fetched_at=when or dates.utc_now(), received=len(jobs)) | changes)))


def ingest(catalog, jobs, when=None, board=None, **changes):
    board = board or employer()
    run = catalog.start_run([board])
    outcome = catalog.ingest(run, batch(jobs, when, **changes), board)
    catalog.finish_run(run, outcome)
    return outcome


def test_additive_migration_keeps_legacy_tracker_rows(tmp_path):
    bind = create_engine("sqlite:///" + (tmp_path / "legacy.db").as_posix())
    with bind.begin() as connection:
        connection.execute(text("CREATE TABLE applications (id INTEGER PRIMARY KEY, title TEXT, notes TEXT)"))
        connection.execute(text("INSERT INTO applications VALUES (1, 'Existing job', 'Preserve owner data')"))
    Catalog(bind)
    Catalog(bind)
    with bind.connect() as connection:
        assert connection.execute(text("SELECT * FROM applications")).all() == [(1,"Existing job","Preserve owner data")]
        assert connection.execute(text("SELECT version FROM catalog_schema_versions")).all() == [(1,)]
    bind.dispose()


def test_future_catalog_version_refuses_migration(catalog):
    with Session(catalog.bind) as db:
        db.add(CatalogVersion(version=2))
        db.commit()
    with pytest.raises(ValueError, match="newer"):
        Catalog(catalog.bind)


def test_idempotent_stable_jobs_and_versions(catalog, monkeypatch):
    first = dates.utc_now()
    job = posting()
    initial = ingest(catalog, [job, job])
    assert initial["new"] == 1 and initial["duplicates"] == 1
    later = first + timedelta(hours=2)
    monkeypatch.setattr(dates, "utc_now", lambda: later)
    again = ingest(catalog, [job], later)
    assert again["new"] == 0 and again["changes"] == 0
    restored = Catalog(catalog.bind).get(job.id)
    assert restored.id == job.id and restored.first_seen_at == first
    assert restored.last_seen_at == later and restored.last_verified_at == later
    assert len(restored.source_observations) == 1
    ingest(catalog, [job.model_copy(update={"description":"Changed job evidence","description_hash":"new-hash"})], later)
    with Session(catalog.bind) as db:
        assert len(list(db.scalars(select(CatalogJob)))) == 1
        assert len(list(db.scalars(select(JobVersion)))) == 2


@pytest.mark.parametrize("status", ["failed","partial","timeout","rate_limited","unavailable","restricted"])
def test_failed_or_incomplete_sources_cannot_mark_missing_jobs(catalog, status):
    job = posting()
    ingest(catalog,[job])
    ingest(catalog,[],dates.utc_now()+timedelta(days=2),status=status,complete=False)
    assert catalog.get(job.id).listing_status == "active"


def test_cached_complete_snapshot_does_not_close_or_reverify(catalog):
    job = posting()
    ingest(catalog,[job])
    initial = catalog.get(job.id)
    ingest(catalog,[],dates.utc_now()+timedelta(days=2),from_cache=True)
    restored = catalog.get(job.id)
    assert restored.listing_status == "active" and restored.last_verified_at == initial.last_verified_at


def test_complete_missing_snapshot_only_marks_stale_by_default(catalog):
    job = posting()
    ingest(catalog,[job])
    ingest(catalog,[],dates.utc_now()+timedelta(days=1))
    ingest(catalog,[],dates.utc_now()+timedelta(days=3))
    assert catalog.get(job.id).listing_status == "possibly_stale"
    ingest(catalog,[job],dates.utc_now()+timedelta(days=4))
    assert catalog.get(job.id).listing_status == "active"


def test_opt_in_closure_requires_two_uncached_complete_snapshots_and_24_hours(catalog):
    job = posting()
    board = employer(closure_policy="two_complete_snapshots")
    initial = dates.utc_now()
    ingest(catalog,[job],initial,board)
    ingest(catalog,[],initial+timedelta(hours=1),board)
    ingest(catalog,[],initial+timedelta(hours=2),board)
    assert catalog.get(job.id).listing_status == "possibly_stale"
    ingest(catalog,[],initial+timedelta(hours=26),board)
    assert catalog.get(job.id).listing_status == "closed"


def test_distinct_requisitions_and_city_remote_variants_are_not_merged(catalog):
    job = posting()
    variants = [
        job.model_copy(update={"id":"job_req2","provider_job_id":"102","requisition_id":"REQ-2"}),
        job.model_copy(update={"id":"job_city","provider_job_id":"103","location":"Paris, France",
                               "structured_locations":[], "requisition_id":"REQ-3"}),
        job.model_copy(update={"id":"job_remote","provider_job_id":"104","workplace_type":"remote","requisition_id":"REQ-4"}),
    ]
    assert all(identity_reason(job, other) is None for other in variants)
    result = ingest(catalog,[job,*variants])
    assert result["new"] == 4 and len(catalog.list_jobs()) == 4


def test_same_title_same_city_different_posting_ids_without_requisition_stay_distinct(catalog):
    first = posting(requisition_id=None)
    other = first.model_copy(update={"id":"job_second", "provider_job_id":"different", "original_url":first.original_url})
    assert identity_reason(first,other) is None
    assert ingest(catalog,[first,other])["new"] == 2


def test_aggregator_observation_prefers_verified_official_link(catalog):
    official = posting()
    ingest(catalog,[official])
    secondary = official.model_copy(update={"id":"aggregator-1","source":"arbeitnow","provider_job_id":"agg-1",
        "url":"https://www.arbeitnow.com/jobs/fixture?utm_source=x", "original_url":"https://www.arbeitnow.com/jobs/fixture",
        "canonical_url":"https://www.arbeitnow.com/jobs/fixture","application_url":"","employer_verified":False,
        "source_classification":"aggregator"})
    checked = catalog.get(official.id).last_verified_at
    result = ingest(catalog,[secondary.model_copy(update={"listing_status":"unknown"})],
        dates.utc_now()+timedelta(days=1), source="arbeitnow", provider="arbeitnow", employer_id=None)
    assert result["new"] == 0
    record = catalog.get(official.id)
    assert record.employer_verified and record.application_url == official.application_url
    assert record.listing_status == "active" and record.last_verified_at == checked
    assert {observation["provider"] for observation in record.source_observations} == {"greenhouse","arbeitnow"}
    with Session(catalog.bind) as db:
        assert len(list(db.scalars(select(Observation)))) == 2


def test_secondary_observation_cannot_reactivate_missing_official_job(catalog):
    official = posting()
    ingest(catalog,[official])
    later = dates.utc_now()+timedelta(days=2)
    secondary = official.model_copy(update={"id":"agg","source":"arbeitnow","provider_job_id":"agg",
        "employer_verified":False,"source_classification":"aggregator","listing_status":"unknown"})
    ingest(catalog,[secondary],later,source="arbeitnow",provider="arbeitnow",employer_id=None)
    ingest(catalog,[],later)
    assert catalog.get(official.id).listing_status == "possibly_stale"
    ingest(catalog,[secondary],later+timedelta(hours=1),source="arbeitnow",provider="arbeitnow",employer_id=None)
    assert catalog.get(official.id).listing_status == "possibly_stale"


def test_catalog_indexes_unrelated_jobs_before_identity_comparisons(catalog,monkeypatch):
    import app.discovery.catalog as module
    original = module.identity_reason
    comparison = Mock(side_effect=original)
    monkeypatch.setattr(module,"identity_reason",comparison)
    jobs = [posting(id=f"job_{i}",provider_job_id=str(i),requisition_id=None,
        title=f"Engineer {i}",description_hash=f"hash-{i}",url=f"https://example.org/jobs/{i}",
        original_url=f"https://example.org/jobs/{i}",canonical_url=f"https://example.org/jobs/{i}",
        application_url=f"https://example.org/jobs/{i}") for i in range(100)]
    assert ingest(catalog,jobs)["new"] == 100
    assert comparison.call_count == 0


def test_unmatched_aggregator_does_not_gain_official_status(catalog):
    job = posting(id="agg-unknown",source="remotive",provider_job_id="remote-1",employer_id=None,
        employer_verified=False,source_classification="aggregator",requisition_id=None,
        description="Different work",description_hash="different",application_url="")
    ingest(catalog,[job],source="remotive",provider="remotive",employer_id=None)
    assert not catalog.get(job.id).employer_verified
    assert catalog.get(job.id).application_url == ""


def test_tracking_url_merge_preserves_all_observations(catalog):
    official = posting(requisition_id=None)
    ingest(catalog,[official])
    other = official.model_copy(update={"id":"other-observation","provider_job_id":"cross-provider-1",
        "source":"lever","original_url":official.original_url+"?utm_source=fixture", "requisition_id":None})
    assert identity_reason(official,other) == "canonical_url"
    assert ingest(catalog,[other],source="lever:fixture",provider="lever")["new"] == 0


@pytest.mark.parametrize("query,text_value,expected", [
    ("AI engineer OR data analyst","KI-Ingenieur für neue Systeme",True),
    ("research scientist AND Python","Wissenschaftlicher Mitarbeiter, Python",True),
    ("research scientist AND Python","Research Scientist - Biology",False),
    ('"data engineer" OR "data analyst"',"Data Engineer",True),
    ("PhD","Doktorandin Machine Learning",True),
    ("working student","Werkstudent Data Science",True),
    ("internship","Praktikum Softwareentwicklung",True),
    ("C++","C++ Engineer",True),
    ("R","Director",False),
    ("SQL","NoSQL Engineer",False),
])
def test_structured_query_and_bilingual_boundaries(query,text_value,expected):
    job = posting(title=text_value,description="",listing_status="active")
    assert matches(job,query,[],24,DiscoveryOptions()) is expected


@pytest.mark.parametrize("query", ["OR Python","Python OR","Python AND","NOT Python",'"unclosed'])
def test_invalid_query_is_explicit(query):
    with pytest.raises(ValueError):
        parse_query(query)


def test_verified_publication_never_uses_update_or_discovery_dates(catalog):
    job = posting(first_seen_at=dates.utc_now(),last_seen_at=dates.utc_now(),source_updated_at=dates.utc_now())
    assert not matches(job,"Python",[],24,DiscoveryOptions(freshness_mode="verified_publication"))
    assert not matches(job,"Python",[],24,DiscoveryOptions(freshness_mode="last_published"))
    assert matches(job,"Python",[],24,DiscoveryOptions(freshness_mode="new_to_system"))
    assert matches(job,"Python",[],24,DiscoveryOptions(freshness_mode="available"))


def test_location_employment_and_remote_filters():
    job = posting(workplace_type="hybrid",employment_type="Full-time",country_codes=["DE"],location="Berlin")
    assert matches(job,"Python",["Germany"],24,DiscoveryOptions(employment_types=["Full time"]))
    assert not matches(job,"Python",["Austria"],24,DiscoveryOptions())
    assert not matches(job,"Python",[],24,DiscoveryOptions(workplace_types=["remote"]))
    assert matches(job,"Python",[],24,DiscoveryOptions(workplace_types=["hybrid"]))


def test_deadline_keeps_healthy_results_and_late_workers_cannot_write(catalog, monkeypatch):
    from app.discovery.ats import OfficialConnector
    release, finished = Event(), Event()
    healthy = employer(id="healthy",board_id="healthy",observed_board_url="https://job-boards.greenhouse.io/healthy")
    slow = employer("lever",id="slow",board_id="slow",observed_board_url="https://jobs.lever.co/slow")
    def fetch(self, client, options):
        board = self.employer
        if board.id == "slow":
            release.wait(timeout=2)
            finished.set()
        job = posting(id="job_"+board.id,employer_id=board.id,source=board.provider)
        return BoardBatch(jobs=[job],diagnostic=SourceResult(source=self.name,provider=board.provider,
            employer_id=board.id,status="successful",complete=True,received=1,fetched_at=dates.utc_now()))
    monkeypatch.setattr(OfficialConnector,"fetch",fetch)
    fake_client = lambda *args: Mock(session=Mock(close=Mock()))
    result = discover_jobs("*",[],24,10,DiscoveryOptions(deadline_seconds=0.1),registry=[healthy,slow],
        catalog=catalog,client_factory=fake_client)
    assert [job.id for job in result] == ["job_healthy"]
    assert any(d["status"] == "timeout" and d["employer_id"] == "slow" for d in result.diagnostics)
    release.set()
    assert finished.wait(timeout=1)
    assert catalog.get("job_slow") is None


def test_default_catalog_does_not_contain_cv_fields(catalog):
    job = posting()
    ingest(catalog,[job])
    with catalog.bind.connect() as connection:
        columns = connection.execute(text("PRAGMA table_info(catalog_jobs)")).all()
        assert not any("cv" in column[1].lower() or "resume" in column[1].lower() for column in columns)
    assert catalog.latest_runs()[0]["statistics"]["new"] == 1
