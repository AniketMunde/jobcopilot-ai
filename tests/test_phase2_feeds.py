from copy import deepcopy
import json
from pathlib import Path

import pytest

from app.discovery.aggregators import PublicFeedConnector
from app.discovery.models import DiscoveryOptions
from app.discovery.engine import discover_jobs
from app.discovery.ats import OfficialConnector
from app.discovery.query import matches
from tests.test_phase2_ats import client, employer, Response
from tests.test_phase2_catalog import posting, batch


FIXTURES = json.loads((Path(__file__).parent/"fixtures/connectors.json").read_text())


@pytest.mark.parametrize("provider",["arbeitnow","remotive"])
def test_optional_feed_metadata_and_malformed_record_isolation(tmp_path,provider):
    payload = deepcopy(FIXTURES[provider])
    key = "data" if provider == "arbeitnow" else "jobs"
    good = payload[key][0] | {"slug":"fixture-1","id":1}
    payload[key] = [good | {"location":[] ,"salary":{}}, good | {"id":2,"slug":"fixture-2"},
                    good | {"title":42}]
    transport,options,_ = client(tmp_path,[Response(status=404),Response(payload)])
    result = PublicFeedConnector(provider,[employer()]).fetch(transport,options)
    assert result.diagnostic.status == "partial" and result.diagnostic.rejected == 2
    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert not job.employer_verified and job.source_classification == "aggregator"
    assert not job.application_url and job.last_published_at and not job.original_published_at
    assert job.source_evidence[0]["attribution"] == provider
    assert not matches(job,"Python",[],24,DiscoveryOptions(freshness_mode="verified_publication",official_only=False))


def test_feed_pagination_cannot_change_host_or_repeat(tmp_path):
    good = FIXTURES["arbeitnow"]["data"][0] | {"slug":"fixture"}
    payload = {"data":[good],"links":{"next":"https://api.lever.co/v0/postings/fixture"}}
    transport,options,session = client(tmp_path,[Response(status=404),Response(payload)])
    result = PublicFeedConnector("arbeitnow",[employer()]).fetch(transport,options)
    assert result.diagnostic.reason == "unapproved_pagination_url" and len(session.calls) == 2
    assert len(result.jobs) == 1 and not result.diagnostic.complete


def test_discovery_duplicate_count_counts_each_merge_once(catalog,monkeypatch):
    from unittest.mock import Mock
    official = posting()
    secondary = official.model_copy(update={"id":"job_agg","source":"arbeitnow","provider_job_id":"agg",
        "employer_verified":False,"source_classification":"aggregator"})
    monkeypatch.setattr(OfficialConnector,"fetch",lambda *args: batch([official]))
    def feed(self,*args):
        return batch([secondary] if self.provider == "arbeitnow" else [],
            source=self.provider,provider=self.provider,employer_id=None)
    monkeypatch.setattr(PublicFeedConnector,"fetch",feed)
    result = discover_jobs("*",[],24,10,DiscoveryOptions(official_only=False,include_aggregators=True),
        registry=[employer()],catalog=catalog,client_factory=lambda *args:Mock(session=Mock()))
    assert len(result) == 1 and result.statistics["parsed"] == 2
    assert result.statistics["deduplicated"] == 1


def test_enabled_board_with_unavailable_policy_marks_result_incomplete(catalog,monkeypatch):
    from unittest.mock import Mock
    monkeypatch.setattr(OfficialConnector,"fetch",lambda *args: batch([],
        status="restricted",reason="robots_unverified",complete=False))
    result = discover_jobs("*",[],24,10,registry=[employer()],catalog=catalog,
        client_factory=lambda *args:Mock(session=Mock()))
    assert result.statistics["partial"] and not result


def test_explicit_ashby_provider_reports_restriction_without_network(catalog,monkeypatch):
    from unittest.mock import Mock
    client_factory = Mock(side_effect=AssertionError("No request allowed"))
    result = discover_jobs("*",[],24,10,DiscoveryOptions(providers=["ashby"]),
        registry=[employer("ashby",policy_status="restricted")],catalog=catalog,client_factory=client_factory)
    assert any(d["provider"] == "ashby" and d["status"] == "restricted" for d in result.diagnostics)
    client_factory.assert_not_called()
    with pytest.raises(ValueError,match="Legacy"):
        discover_jobs("*",[],24,10,DiscoveryOptions(mode="legacy"),catalog=catalog)


@pytest.fixture
def catalog(tmp_path):
    from sqlalchemy import create_engine
    from app.discovery.catalog import Catalog
    bind = create_engine("sqlite:///"+(tmp_path/"catalog.db").as_posix())
    yield Catalog(bind)
    bind.dispose()
