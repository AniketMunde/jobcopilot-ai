from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest
import requests

from app.discovery.ats import OfficialConnector, parse_posting
from app.discovery.http import PublicClient, RequestBudget, RetrievalError
from app.discovery.models import Employer, DiscoveryOptions
from app.discovery.registry import load_registry

FIXTURES = json.loads((Path(__file__).parent / "fixtures/official_ats.json").read_text())


def employer(provider="greenhouse", region="global", **kwargs):
    host = {"greenhouse": "job-boards.greenhouse.io", "lever": "jobs.eu.lever.co" if region == "eu" else "jobs.lever.co",
            "ashby": "jobs.ashbyhq.com"}[provider]
    data = dict(id="fixture", name="Fixture Employer", corporate_domain="example.org",
        careers_url="https://example.org/careers", industry="synthetic test",
        provider=provider, board_id="fixture", region=region, policy_status="public_read_local_only",
        enabled=provider != "ashby", last_verified="2026-12-21",
        evidence_url="https://example.org/careers", observed_board_url=f"https://{host}/fixture",
        policy_evidence_url="https://example.org/policy")
    return Employer(**(data | kwargs))


class Response:
    def __init__(self, data=None, status=200, headers=None, raw=None):
        self.body = raw if raw is not None else json.dumps(data).encode()
        self.status_code, self.headers = status, headers or {}
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def iter_content(self, chunk_size=65536):
        for start in range(0, len(self.body), chunk_size):
            yield self.body[start:start+chunk_size]


class Session:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []
        self.trust_env = True
    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response
    def close(self):
        pass


def client(tmp_path, responses, **kwargs):
    options = DiscoveryOptions(**kwargs)
    session = Session(responses)
    result = PublicClient(RequestBudget(options.max_requests, options.deadline_seconds),
                          tmp_path, options, session=session, sleep=lambda seconds: None, jitter=lambda: 0)
    return result, options, session


def test_registry_checked_in_is_strict_and_ashby_never_enabled():
    registry = load_registry()
    assert len(registry) >= 40
    assert len({row.id for row in registry}) == len(registry)
    assert any(row.enabled and row.provider == "greenhouse" for row in registry)
    assert any(row.enabled and row.provider == "lever" for row in registry)
    assert all(not row.enabled for row in registry if row.provider == "ashby")
    assert all(row.board_id and row.evidence_url for row in registry if row.enabled)


@pytest.mark.parametrize("changes", [
    {"board_id": None}, {"evidence_url": None}, {"policy_evidence_url":None},
    {"observed_board_url": "https://jobs.lever.co/different"},
    {"policy_status": "restricted"}, {"corporate_domain": "127.0.0.1"},
    {"evidence_url": "https://unrelated.example.com/careers"},
    {"careers_url": "http://example.org/careers"}, {"board_id": "../private"},
])
def test_registry_rejects_unverified_enabled_boards(changes):
    with pytest.raises(ValueError):
        employer(**changes)


def test_registry_rejects_ashby_enable_and_duplicate_ids(tmp_path):
    with pytest.raises(ValueError):
        employer("ashby", enabled=True)
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"employers": [employer().model_dump(mode="json")]*2}))
    with pytest.raises(ValueError, match="Duplicate"):
        load_registry(path)


def test_greenhouse_timestamp_and_safe_content():
    job = parse_posting("greenhouse", FIXTURES["greenhouse"]["jobs"][0], employer())
    assert job.provider_job_id == "101" and job.requisition_id == "REQ-1"
    assert job.employer_verified
    assert "C++" in job.description and "script" not in job.description
    assert job.posted_at is None and job.original_published_at is None
    assert job.source_updated_at == datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    assert job.country_codes == [] and job.workplace_type is None
    assert job.application_url == job.original_url


def test_registry_rejects_future_schema_and_normalized_alias_collision(tmp_path):
    path = tmp_path/"registry.json"
    rows = [employer(aliases=["Fixture-A"]).model_dump(mode="json"),
            employer(id="other",name="Fixture A",enabled=False).model_dump(mode="json")]
    path.write_text(json.dumps({"schema_version":1,"employers":rows}))
    with pytest.raises(ValueError,match="Ambiguous"):
        load_registry(path)
    path.write_text(json.dumps({"schema_version":2,"employers":[]}))
    with pytest.raises(ValueError,match="schema"):
        load_registry(path)


def test_lever_creation_is_not_publication_and_multiple_locations():
    job = parse_posting("lever", FIXTURES["lever"][0], employer("lever"))
    assert job.posted_at is None and job.original_published_at is None
    assert job.source_updated_at is None
    assert len(job.structured_locations) == 2
    assert job.workplace_type == "hybrid" and not job.remote
    assert job.salary_metadata["currency"] == "EUR"
    assert job.employment_type == "Full-time"
    assert job.application_url.endswith("/apply")


def test_ashby_offline_parser_keeps_last_publication_separate():
    item = FIXTURES["ashby"]["jobs"][0]
    job = parse_posting("ashby", item, employer("ashby", policy_status="restricted"))
    assert job.original_published_at is None and job.posted_at is None
    assert job.last_published_at is not None and not job.employer_verified
    assert job.workplace_type == "hybrid" and not job.remote
    assert job.country_codes == ["DEU", "FRA"]
    assert parse_posting("ashby", item | {"isListed": False}, employer("ashby")) is None
    assert parse_posting("ashby", {k:v for k,v in item.items() if k != "isListed"}, employer("ashby")) is None


def test_restricted_ashby_is_not_requested(tmp_path):
    transport, options, session = client(tmp_path, [])
    result = OfficialConnector(employer("ashby", policy_status="restricted")).fetch(transport, options)
    assert result.diagnostic.status == "restricted" and not session.calls


@pytest.mark.parametrize("data", [{}, {"jobs": {}}, ["wrong envelope"]])
def test_schema_change_is_observable(tmp_path, data):
    transport, options, session = client(tmp_path, [Response(status=404), Response(data)])
    batch = OfficialConnector(employer()).fetch(transport, options)
    assert batch.diagnostic.status == "failed"
    assert batch.diagnostic.reason == "schema_changed"


def test_invalid_record_does_not_discard_healthy_posting(tmp_path):
    payload = deepcopy(FIXTURES["greenhouse"])
    payload["jobs"].append({"title":"missing ID"})
    payload["meta"]["total"] = 2
    transport, options, _ = client(tmp_path, [Response(status=404), Response(payload)])
    batch = OfficialConnector(employer()).fetch(transport, options)
    assert len(batch.jobs) == 1
    assert batch.diagnostic.status == "partial" and not batch.diagnostic.complete


def test_lever_european_endpoint_pagination_and_partial_failure(tmp_path):
    item = FIXTURES["lever"][0] | {"hostedUrl":"https://jobs.eu.lever.co/fixture/f-1",
                                  "applyUrl":"https://jobs.eu.lever.co/fixture/f-1/apply"}
    page = [item | {"id":f"id-{index}"} for index in range(100)]
    transport, options, session = client(tmp_path, [Response(status=404), Response(page),
        requests.Timeout("private exception")], max_retries=0)
    batch = OfficialConnector(employer("lever", "eu")).fetch(transport, options)
    assert len(batch.jobs) == 100 and batch.diagnostic.status == "partial"
    assert not batch.diagnostic.complete
    assert any("api.eu.lever.co" in call[0] and "skip=100" in call[0] for call in session.calls)
    assert "private" not in batch.diagnostic.model_dump_json()


def test_greenhouse_first_published_only_when_explicit():
    item = FIXTURES["greenhouse"]["jobs"][0] | {"first_published":"2026-12-19T12:00:00Z"}
    assert parse_posting("greenhouse", item, employer()).original_published_at is not None


def test_board_quota_stops_parsing_and_never_claims_complete_snapshot(tmp_path,monkeypatch):
    import app.discovery.ats as module
    from unittest.mock import Mock
    payload = deepcopy(FIXTURES["greenhouse"])
    payload["jobs"] *= 10
    payload["meta"]["total"] = 10
    parser = Mock(wraps=module.parse_posting)
    monkeypatch.setattr(module,"parse_posting",parser)
    transport,options,_ = client(tmp_path,[Response(status=404),Response(payload)],per_board_limit=2)
    result = OfficialConnector(employer()).fetch(transport,options)
    assert len(result.jobs) == 2 and parser.call_count == 2
    assert result.diagnostic.status == "partial" and not result.diagnostic.complete
    assert result.diagnostic.received == 10


@pytest.mark.parametrize("url", ["http://api.lever.co/v0/postings/fixture",
    "https://127.0.0.1/v0/postings/fixture", "https://api.ashbyhq.com/posting-api/job-board/fixture",
    "https://boards-api.greenhouse.io/v1/boards/fixture/applications",
    "https://user:pass@api.lever.co/v0/postings/fixture",
    "https://:pass@api.lever.co/v0/postings/fixture"])
def test_transport_rejects_unapproved_endpoints(tmp_path, url):
    transport, _, session = client(tmp_path, [])
    with pytest.raises(RetrievalError) as error:
        transport.get_json(url)
    assert error.value.status == "restricted" and not session.calls


def test_http_cache_survives_client_restart_and_robots_are_cached(tmp_path):
    url = "https://boards-api.greenhouse.io/v1/boards/fixture/jobs?content=true"
    first, options, session = client(tmp_path, [Response(status=404), Response({"jobs":[]})])
    first.check_robots(url)
    result = first.get_json(url)
    assert not result.cached and len(session.calls) == 2 and not session.trust_env
    second, _, session2 = client(tmp_path, [])
    second.check_robots(url)
    cached = second.get_json(url)
    assert cached.cached and cached.fetched_at == result.fetched_at
    assert not session2.calls


def test_robots_denial_never_falls_back_to_html_or_other_host(tmp_path):
    transport, options, session = client(tmp_path,
        [Response(raw=b"User-agent: *\nDisallow: /v1/boards/\n")])
    batch = OfficialConnector(employer()).fetch(transport, options)
    assert batch.diagnostic.status == "restricted"
    assert batch.diagnostic.reason == "robots_denied"
    assert len(session.calls) == 1


@pytest.mark.parametrize("status,expected", [(401,"restricted"),(403,"restricted"),(404,"unavailable"),
                                          (410,"unavailable"),(302,"restricted"),(500,"failed")])
def test_http_failures_remain_distinct(tmp_path, status, expected):
    transport, _, _ = client(tmp_path, [Response(status=status)], max_retries=0)
    with pytest.raises(RetrievalError) as error:
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    assert error.value.status == expected


def test_invalid_json_and_timeout(tmp_path):
    transport, _, _ = client(tmp_path, [Response(raw=b"not JSON")])
    with pytest.raises(RetrievalError, match="invalid_json"):
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    transport, _, session = client(tmp_path, [requests.Timeout(), requests.Timeout()])
    with pytest.raises(RetrievalError) as error:
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    assert error.value.status == "timeout" and len(session.calls) == 2


def test_retry_after_and_persisted_provider_cooldown(tmp_path):
    transport, _, session = client(tmp_path, [Response(status=429,headers={"Retry-After":"120"})])
    with pytest.raises(RetrievalError) as error:
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    assert error.value.status == "rate_limited" and error.value.retry_after == 120
    second, _, session2 = client(tmp_path, [])
    with pytest.raises(RetrievalError, match="provider_cooldown"):
        second.get_json("https://api.lever.co/v0/postings/other")
    assert len(session.calls) == 1 and not session2.calls


def test_retry_recovers_and_no_store_is_respected(tmp_path):
    transport, _, session = client(tmp_path, [Response(status=500), Response([],headers={"Cache-Control":"no-store"})])
    assert transport.get_json("https://api.lever.co/v0/postings/fixture").data == []
    assert len(session.calls) == 2
    assert not list(tmp_path.glob("*.json"))


def test_request_budget_is_enforced_without_http(tmp_path):
    transport, _, session = client(tmp_path, [])
    transport.budget.remaining = 0
    with pytest.raises(RetrievalError, match="request_budget_exhausted"):
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    assert not session.calls


def test_valid_cache_can_be_read_during_provider_cooldown(tmp_path):
    url = "https://api.lever.co/v0/postings/fixture"
    first,_,_ = client(tmp_path,[Response([]),Response(status=429,headers={"Retry-After":"120"})])
    first.get_json(url)
    with pytest.raises(RetrievalError):
        first.get_json("https://api.lever.co/v0/postings/other")
    second,_,session = client(tmp_path,[])
    assert second.get_json(url).cached and not session.calls


def test_no_store_does_not_override_provider_minimum_refresh_interval(tmp_path):
    url = "https://remotive.com/api/remote-jobs"
    first,_,_ = client(tmp_path,[Response({},headers={"Cache-Control":"no-store"})])
    first.get_json(url,minimum_interval=21600)
    second,_,session = client(tmp_path,[])
    with pytest.raises(RetrievalError,match="provider_refresh_interval"):
        second.get_json(url,minimum_interval=21600)
    assert not session.calls


def test_unwritable_cache_does_not_discard_successful_response(tmp_path):
    directory = tmp_path/"file"
    directory.write_text("Not a directory")
    transport,_,_ = client(directory,[Response([])])
    assert transport.get_json("https://api.lever.co/v0/postings/fixture").data == []


def test_provider_identity_and_bad_application_link():
    item = FIXTURES["lever"][0] | {"applyUrl":"https://attacker.example.net/upload"}
    with pytest.raises(ValueError):
        parse_posting("lever", item, employer("lever"))
    assert parse_posting("greenhouse", FIXTURES["greenhouse"]["jobs"][0] | {"internal_job_id":None}, employer()) is None
