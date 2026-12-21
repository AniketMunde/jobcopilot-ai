import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from app.connectors.registry import get_connectors
from app.services.job_search import search_jobs
from app.core.config import get_settings


FIXTURES=json.loads((Path(__file__).parent/"fixtures"/"connectors.json").read_text())


@pytest.fixture
def configured(monkeypatch):
    settings=get_settings()
    for key in ("adzuna_app_id","adzuna_app_key","jooble_api_key","google_cse_api_key","google_cse_id"):
        monkeypatch.setattr(settings,key,"fixture-key")
    return settings


@pytest.mark.parametrize("name", ["arbeitnow","remotive","adzuna","jooble","google_cse","berlin_startup_jobs"])
def test_connector_fixture_and_observable_timeout(monkeypatch, configured, name):
    connector=next(c for c in get_connectors(False) if c.name==name)
    response=Mock()
    response.json.return_value=FIXTURES.get(name,{})
    response.content=b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Fixture</title>
    <item><title>Python Engineer at Fixture Employer</title><link>https://jobs.example.org/rss</link>
    <description>Python SQL engineering</description><pubDate>Sun, 20 Dec 2026 12:00:00 GMT</pubDate></item>
    </channel></rss>"""
    response.raise_for_status.return_value=None
    monkeypatch.setattr(requests,"get",Mock(return_value=response))
    monkeypatch.setattr(requests,"post",Mock(return_value=response))
    jobs=connector.search("Python",["Germany","Europe Remote"],24,10)
    assert jobs
    assert all(j.source==name for j in jobs)
    if name=="google_cse":
        assert jobs[0].posted_at is None
        assert jobs[0].location == ""
    import app.services.job_search as js
    monkeypatch.setattr(js,"get_connectors",lambda **kw:[connector])
    def timeout(*args,**kwargs):
        raise requests.Timeout("PRIVATE URL fixture-key")
    monkeypatch.setattr(requests,"get",timeout)
    monkeypatch.setattr(requests,"post",timeout)
    results=search_jobs("Python",["Germany"],24,10)
    assert results == []
    assert results.diagnostics[0]["status"] == "timeout"
    assert "PRIVATE" not in repr(results.diagnostics)
    assert "fixture-key" not in repr(results.diagnostics)


def test_missing_partial_and_denied_credentials(monkeypatch):
    import app.services.job_search as js
    connectors=get_connectors(False)[:3]
    monkeypatch.setattr(js,"get_connectors",lambda **kw:connectors)
    results=search_jobs("Python",["Germany"],24,10)
    assert [d["status"] for d in results.diagnostics] == ["skipped"]*3
    monkeypatch.setattr(get_settings(),"adzuna_app_id","fixture")
    assert search_jobs("Python",["Germany"],24,10).diagnostics[0]["status"] == "configuration_error"
    monkeypatch.setattr(get_settings(),"adzuna_app_key","fixture")
    response=Mock(status_code=401)
    error=requests.HTTPError("SECRET",response=response)
    monkeypatch.setattr(requests,"get",Mock(side_effect=error))
    assert search_jobs("Python",["Germany"],24,10).diagnostics[0]["reason"] == "http_401"


@pytest.mark.parametrize("error,status", [(requests.ConnectionError("secret"),"failed"),
    (ValueError("private response"),"failed"),(requests.Timeout(),"timeout")])
def test_failure_never_looks_empty(monkeypatch, error, status):
    import app.services.job_search as js
    connector=Mock(name="connector")
    connector.name="fixture"
    connector.search.side_effect=error
    monkeypatch.setattr(js,"get_connectors",lambda **kw:[connector])
    result=search_jobs("Python",["Germany"],24,10)
    assert result.diagnostics[0]["status"] == status


def test_search_filters_freshness_locations_urls_and_duplicates(monkeypatch, job):
    import app.services.job_search as js
    def connector(name,jobs):
        c=Mock()
        c.name=name
        c.search.return_value=jobs
        return c
    duplicate=job.model_copy(update={"id":"dupe","url":job.url+"?utm_source=fixture"})
    unknown=job.model_copy(update={"id":"unknown","posted_at":None})
    outside=job.model_copy(update={"id":"outside","location":"Vienna, Austria"})
    invalid=job.model_copy(update={"id":"bad","url":"javascript:alert(1)"})
    case_sensitive=job.model_copy(update={"id":"case","url":"https://jobs.example.org/role/a","title":"Python Developer"})
    sources=[connector("first",[job,unknown,outside,invalid,duplicate]),
             connector("empty",[]),connector("second",[duplicate,case_sensitive])]
    monkeypatch.setattr(js,"get_connectors",lambda **kw:sources)
    result=search_jobs("Python",["Germany"],24,10)
    assert [j.id for j in result] == [job.id,"case"]
    assert [d["status"] for d in result.diagnostics] == ["successful","empty","successful"]
    assert result.diagnostics[0]["rejected"] == 3
    assert result.diagnostics[0]["duplicates"] == 1
    assert result.diagnostics[2]["duplicates"] == 1
    assert job.source == "fixture"
    # Diagnostics are scoped to each call; max_jobs doesn't hide later source health.
    assert len(search_jobs("Python",["Germany"],24,1).diagnostics) == 3
    sources[0].search.return_value=[]
    assert result.diagnostics[0]["received"] == 5


def test_jooble_updated_is_not_publication(monkeypatch, configured):
    from app.connectors.jooble import JoobleConnector
    response=Mock()
    response.raise_for_status.return_value=None
    response.json.return_value={"jobs":[{"title":"Python","company":"Fixture","updated":"2026-12-20T12:00:00Z","link":"https://jobs.example.org/j","location":"Germany"}]}
    monkeypatch.setattr(requests,"post",Mock(return_value=response))
    assert JoobleConnector().search("Python",["Germany"],24,10) == []


@pytest.mark.parametrize("name", ["arbeitnow", "remotive"])
def test_public_feed_filters_before_result_limit(monkeypatch, name):
    from copy import deepcopy
    connector = next(c for c in get_connectors(False) if c.name == name)
    payload = deepcopy(FIXTURES[name])
    key = "data" if name == "arbeitnow" else "jobs"
    relevant = payload[key][0]
    irrelevant = relevant | {"title": "Florist", "description": "Flowers"}
    payload[key] = [irrelevant] * 15 + [relevant]
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = payload
    monkeypatch.setattr(requests, "get", Mock(return_value=response))
    jobs = connector.search("Python", ["Germany", "Europe Remote"], 24, 1)
    assert len(jobs) == 1 and jobs[0].title == "Python Engineer"
