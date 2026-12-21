"""Tests never use the user's .env, tracker, models or live network."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
import pytest
import requests
import socket
import ipaddress

_TEST_DATA = TemporaryDirectory(prefix="jobcopilot-tests-")
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(_TEST_DATA.name) / "tracker.db").as_posix()
os.environ["USE_LOCAL_MODELS"] = "false"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["DISCOVERY_CACHE_DIR"] = str(Path(_TEST_DATA.name) / "cache")
for key in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "JOOBLE_API_KEY", "GOOGLE_CSE_API_KEY", "GOOGLE_CSE_ID"):
    os.environ[key] = ""


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Live HTTP is forbidden in offline tests")
    monkeypatch.setattr(requests.sessions.Session, "request", denied)
    original_connect = socket.socket.connect
    def local_connect(sock, address):
        if sock.family in {socket.AF_INET, socket.AF_INET6}:
            try:
                allowed = ipaddress.ip_address(address[0]).is_loopback
            except ValueError:
                allowed = False
            if not allowed:
                raise AssertionError("External sockets are forbidden in offline tests")
        return original_connect(sock, address)
    monkeypatch.setattr(socket.socket, "connect", local_connect)


@pytest.fixture
def job():
    from app.models.schemas import JobPosting
    from datetime import datetime, timezone
    return JobPosting(id="fixture-python", title="Python Engineer", company="Fixture Employer",
                      location="Berlin, Germany", url="https://jobs.example.org/Role/A",
                      source="fixture", posted_at=datetime(2026, 12, 20, 12, tzinfo=timezone.utc),
                      description="Required Python and SQL. 3 years experience.")


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    from app.utils import datetime_utils
    from datetime import datetime, timezone
    monkeypatch.setattr(datetime_utils, "utc_now", lambda: datetime(2026, 12, 20, 13, tzinfo=timezone.utc))


@pytest.fixture
def fixture_search(monkeypatch, job):
    from app.services.job_search import SearchResults, SourceDiagnostic
    import app.agents.job_search_agent as agent
    def search(*args, **kwargs):
        return SearchResults([job.model_copy(deep=True)], [SourceDiagnostic("fixture", "successful", "matching_jobs", 1, 1)])
    monkeypatch.setattr(agent, "search_jobs", search)
    monkeypatch.setattr(agent, "discover_jobs", search)
    return job


def pytest_sessionfinish(session, exitstatus):
    from app.core.database import engine
    engine.dispose()
    _TEST_DATA.cleanup()
