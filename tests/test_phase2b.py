from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock
from zoneinfo import ZoneInfo
from xml.etree import ElementTree

import pytest
from sqlalchemy import create_engine, text

from app.discovery.ats import OfficialConnector
from app.discovery.aggregators import PublicFeedConnector, xml_items
from app.discovery.catalog import Catalog
from app.discovery.engine import discover_jobs, jobicy_tag
from app.discovery.models import BoardBatch, DiscoveryOptions, SourceResult
from app.discovery.query import matches, contains, remote_region
from app.utils import datetime_utils as dates
from app.utils.job_filters import validated_url
from tests.test_phase2_ats import employer, client, Response, FIXTURES
from tests.test_phase2_catalog import posting, ingest


def test_jobicy_pushdown_preserves_aliases_and_structured_role_override():
    tag = jobicy_tag("unrelated", DiscoveryOptions(role_phrases=["software engineer"]))
    assert tag == "software engineer,softwareentwickler,softwareentwicklerin"
    assert jobicy_tag("Python engineer OR Rust engineer", DiscoveryOptions()) == "Python engineer,Rust engineer"
    assert jobicy_tag("machine learning engineer", DiscoveryOptions()) is not None
    for query in ("*", "Python AND Rust", "C++", "x", "x"*141):
        assert jobicy_tag(query, DiscoveryOptions()) is None
    # Non-ASCII aliases cannot be silently omitted from the server predicate.
    assert jobicy_tag("business analyst", DiscoveryOptions()) is None


@pytest.fixture
def catalog(tmp_path):
    bind = create_engine("sqlite:///"+(tmp_path/"catalog.db").as_posix(),connect_args={"check_same_thread":False})
    value = Catalog(bind)
    yield value
    bind.dispose()


def test_late_relevant_record_survives_irrelevant_prefix_without_html_parsing(tmp_path,catalog,monkeypatch):
    from app.discovery import ats
    payload = deepcopy(FIXTURES["greenhouse"])
    base = payload["jobs"][0]
    payload["jobs"] = [base|{"id":i+1,"title":"Accountant","content":"<p>Accounting only</p>"} for i in range(150)]
    payload["jobs"].append(base|{"id":999,"title":"Robotics Engineer","content":"<p>Robotics Python</p>"})
    payload["meta"]["total"] = 151
    transport,_,session = client(tmp_path,[Response(status=404),Response(payload)])
    soup = Mock(wraps=ats.BeautifulSoup)
    monkeypatch.setattr(ats,"BeautifulSoup",soup)
    result = discover_jobs("Robotics Engineer",[],24,10,
        DiscoveryOptions(retrieval_limit=5,per_board_limit=5),registry=[employer()],catalog=catalog,
        client_factory=lambda *args:transport)
    assert len(result)==1 and result[0].provider_job_id == "999"
    assert soup.call_count == 1 and len(session.calls)==2
    source = next(d for d in result.diagnostics if d["employer_id"]=="fixture")
    assert source["prefiltered"]==150 and source["scanned"]==151
    assert not source["complete"]  # Query scope cannot supply whole-board absence evidence.


def test_adaptive_unused_capacity_redistributed_with_diversity_cap(catalog,monkeypatch):
    boards = [employer(id=name,board_id=name,observed_board_url=f"https://job-boards.greenhouse.io/{name}")
              for name in ("large","small","broken")]
    limits = []
    def fetch(self,transport,options):
        count = {"large":100,"small":1,"broken":0}[self.employer.id]
        size = min(count,options.per_board_limit)
        limits.append((self.employer.id,options.per_board_limit))
        self.can_resume = size<count
        jobs = [posting(id=f"job_{self.employer.id}_{i}",employer_id=self.employer.id,
            provider_job_id=str(i),requisition_id=f"{self.employer.id}-{i}") for i in range(size)]
        return BoardBatch(jobs=jobs,diagnostic=SourceResult(source=self.name,provider="greenhouse",
            employer_id=self.employer.id,status="failed" if not count else "partial" if self.can_resume else "successful",
            reason="source_error" if not count else "board_record_budget" if self.can_resume else "public_board_snapshot",
            complete=count>0 and not self.can_resume,received=count,fetched_at=dates.utc_now()))
    monkeypatch.setattr(OfficialConnector,"fetch",fetch)
    result = discover_jobs("*",[],24,100,DiscoveryOptions(retrieval_limit=20,per_board_limit=20,max_source_fraction=.8),
        registry=boards,catalog=catalog,client_factory=lambda *args:Mock(session=Mock(close=Mock())))
    assert len(result)==17
    assert sum(j.employer_id=="large" for j in result)==16
    assert any(j.employer_id=="small" for j in result)
    assert max(n for source,n in limits if source=="large")>min(n for source,n in limits if source=="large")
    assert result.statistics["parsed"]<=20 and result.statistics["retrieval_partial"]
    assert any(d["reason"]=="source_diversity_cap" for d in result.diagnostics)


def test_catalog_only_search_has_no_source_calls_and_preserves_history(catalog,monkeypatch):
    job = posting(title="Machine Learning Engineer",location="Berlin, Germany")
    ingest(catalog,[job])
    forbidden = Mock(side_effect=AssertionError("No network in catalog search"))
    monkeypatch.setattr(OfficialConnector,"fetch",forbidden)
    result = discover_jobs("Machine Learning Engineer",["Germany"],24,10,
        DiscoveryOptions(action="catalog_only"),catalog=Catalog(catalog.bind),registry=[employer()],client_factory=forbidden)
    assert [j.id for j in result]==[job.id]
    assert result.statistics["requests"]==0 and not result.statistics["network_refresh"]
    assert result[0].first_seen_at==catalog.get(job.id).first_seen_at
    forbidden.assert_not_called()


def test_both_scope_catalog_search_respects_selected_free_sources(catalog):
    official = posting()
    jobs = [official] + [posting(id="job_"+provider,source=provider,employer_id=None,
        company=provider,provider_job_id=provider,requisition_id=provider,employer_verified=False,
        url="https://"+provider+".com/jobs/1",canonical_url="https://"+provider+".com/jobs/1")
        for provider in ("jobicy","wwr")]
    ingest(catalog,jobs)
    result = catalog.search("*",[],24,10,DiscoveryOptions(source_scope="both",free_sources=["jobicy"]))
    assert {job.source for job in result} == {"greenhouse","jobicy"}


def test_wildcard_structured_roles_prefilter_before_candidate_cap(tmp_path,catalog):
    payload = deepcopy(FIXTURES["greenhouse"])
    base = payload["jobs"][0]
    payload["jobs"] = [base|{"id":1,"title":"Accountant","content":"<p>Accounting</p>"},
        base|{"id":2,"title":"Robotics Engineer","content":"<p>Robotics</p>"}]
    payload["meta"]["total"] = 2
    transport,_,_ = client(tmp_path,[Response(status=404),Response(payload)])
    result = discover_jobs("*",[],24,10,DiscoveryOptions(role_phrases=["Robotics Engineer"],
        retrieval_limit=1,per_board_limit=1),registry=[employer()],catalog=catalog,
        client_factory=lambda *args:transport)
    assert [job.provider_job_id for job in result] == ["2"]


def test_catalog_selection_relevance_precedes_publication_and_display(catalog):
    first = posting(id="job_older",title="Python Engineer",provider_job_id="older",requisition_id="older",
        original_published_at=dates.utc_now()-timedelta(days=30))
    recent = posting(id="job_newer",title="Accountant",description="Some Python exposure",
        provider_job_id="newer",requisition_id="newer",original_published_at=dates.utc_now())
    ingest(catalog,[recent,first])
    result = catalog.search("Python",[],24,1,DiscoveryOptions(scored_limit=1))
    assert result[0].id=="job_older"
    assert result.statistics["unique_filtered"]==2 and result.statistics["selected_for_ranking"]==1
    assert result.statistics["partial"]


def test_search_index_additive_backfill_and_unchanged_version_count(catalog):
    job=posting()
    ingest(catalog,[job])
    with catalog.bind.begin() as connection:
        connection.execute(text("DELETE FROM catalog_search_documents"))
    migrated=Catalog(catalog.bind)
    assert migrated.search("Python",[],24,10)
    with catalog.bind.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM job_versions")).scalar()==1
        indexes=connection.execute(text("PRAGMA index_list(catalog_search_documents)")).all()
        assert any("status_publication" in row[1] for row in indexes)
        fts=connection.execute(text("SELECT sqlite_compileoption_used('ENABLE_FTS5')")).scalar()
        assert fts in {0,1}  # Portable fallback does not require the extension.


@pytest.mark.parametrize("offset",[-1,0,1])
def test_exact_original_date_cutoff(catalog,monkeypatch,offset):
    now=datetime(2026,12,24,12,tzinfo=timezone.utc)
    monkeypatch.setattr(dates,"utc_now",lambda:now)
    job=posting(original_published_at=now-timedelta(hours=24)+timedelta(microseconds=offset))
    assert matches(job,"*",[],24,DiscoveryOptions(freshness_mode="verified_publication")) is (offset>=0)


@pytest.mark.parametrize("local",["2026-03-29T03:30:00+02:00","2026-10-25T02:30:00+02:00","2026-10-25T02:30:00+01:00"])
def test_berlin_dst_roundtrip_and_freshness(local,monkeypatch):
    published=dates.parse_datetime(local)
    now=published+timedelta(hours=24)
    monkeypatch.setattr(dates,"utc_now",lambda:now)
    assert published.astimezone(ZoneInfo("Europe/Berlin")).utcoffset() in {timedelta(hours=1),timedelta(hours=2)}
    assert matches(posting(original_published_at=published),"*",[],24,DiscoveryOptions(freshness_mode="verified_publication"))
    assert not matches(posting(original_published_at=now+timedelta(seconds=1)),"*",[],24,DiscoveryOptions(freshness_mode="verified_publication"))


@pytest.mark.parametrize("phrase,title",[("Machine Learning Engineer","ML Engineer"),("Software Engineer","Softwareentwicklerin"),
    ("Research Engineer","Forschungsingenieur"),("Business Analyst","Geschäftsanalyst"),("Praktikum","Internship"),
    ("Werkstudent","Working Student"),("Berufseinstieg","Graduate"),("PhD","Doktorandin")])
def test_bilingual_explicit_role_aliases(phrase,title):
    assert contains(title,phrase)
    assert not contains("Director","R")


@pytest.mark.parametrize("place,workplace,scope,expected",[("Worldwide","remote","europe",True),
    ("Europe","remote","europe",True),("Germany","remote","germany",True),
    ("USA only","remote","europe",False),("Remote","remote","europe",False),
    ("Berlin, Germany","hybrid","germany",False),("Berlin, Germany","onsite","unknown",False)])
def test_remote_eligibility_regions(place,workplace,scope,expected):
    job=posting(location=place,workplace_type=workplace,remote=workplace=="remote")
    assert matches(job,"*",[],24,DiscoveryOptions(remote_scope=scope)) is expected
    if workplace=="hybrid":assert remote_region(job)=="hybrid"


def test_city_country_conjunction_does_not_infer_country():
    options=DiscoveryOptions(countries=["Germany"],cities=["Munich"])
    assert matches(posting(location="München, Deutschland"),"*",[],24,options)
    assert not matches(posting(location="Munich",country="",country_codes=[]),"*",[],24,options)
    assert not matches(posting(location="Berlin, Germany"),"*",[],24,options)


@pytest.mark.parametrize("xml",['<!DOCTYPE x [<!ENTITY e "boom">]><rss><item>&e;</item></rss>',
    '<!ENTITY x SYSTEM "file:///etc/passwd"><rss/>','<rss>\x00</rss>','<html/>','broken'])
def test_untrusted_xml_is_bounded_and_rejects_entities(xml):
    with pytest.raises((ValueError, ElementTree.ParseError)):xml_items(xml)


def test_jobicy_cursor_metadata_and_attribution(tmp_path):
    entry={"id":7,"url":"https://jobicy.com/jobs/test-fixture","jobTitle":"Python Engineer",
        "companyName":"Fixture Employer","jobGeo":"Europe","jobDescription":"<script>bad</script><p>Python</p>",
        "jobType":["Full-Time"],"pubDate":"2026-12-20T12:00:00Z","salaryCurrency":"EUR","salaryMin":100}
    responses=[Response(status=404),Response({"jobs":[entry],"nextCursor":"opaque?&token","hasMore":True}),
        Response({"jobs":[entry|{"id":8}],"nextCursor":None,"hasMore":False})]
    transport,options,session=client(tmp_path,responses)
    batch=PublicFeedConnector("jobicy",[employer()]).fetch(transport,options)
    assert len(batch.jobs)==2 and batch.diagnostic.complete
    assert "cursor=opaque%3F%26token" in session.calls[-1][0]
    job=batch.jobs[0]
    assert not job.employer_verified and not job.application_url and not job.original_published_at
    assert job.last_published_at and "bad" not in job.description
    assert job.salary_metadata["salaryCurrency"]=="EUR"


def test_wwr_rss_attribution_unknown_employer_and_source_date(tmp_path):
    xml='<rss><channel><item><guid>fixture</guid><title>Python Engineer</title><link>https://weworkremotely.com/remote-jobs/fixture</link><region>Europe</region><pubDate>Sun, 20 Dec 2026 12:00:00 GMT</pubDate><description><![CDATA[<p>Python SQL</p>]]></description></item></channel></rss>'
    transport,options,_=client(tmp_path,[Response(status=404),Response(raw=xml.encode())])
    batch=PublicFeedConnector("wwr",[employer()]).fetch(transport,options)
    assert len(batch.jobs)==1 and batch.jobs[0].company=="Unknown"
    assert batch.jobs[0].remote_eligibility=="Europe" and batch.jobs[0].last_published_at
    assert batch.jobs[0].source_evidence[0]["attribution"]=="We Work Remotely"


@pytest.mark.parametrize("url",["https://@example.org/path","https://:password@example.org/path"])
def test_empty_userinfo_urls_are_rejected(url):
    assert validated_url(url)==""


def test_new_api_catalog_search_and_sync_routes_are_separate(monkeypatch,tmp_path):
    from fastapi.testclient import TestClient
    import app.main as main
    from app.discovery.engine import DiscoveryResults
    service=Mock(return_value=DiscoveryResults([],[],{"requests":0},"",[]))
    monkeypatch.setattr(main,"discover_jobs",service)
    with TestClient(main.app,base_url="http://127.0.0.1",client=("127.0.0.1",1234)) as api:
        assert api.post("/catalog/search",json={"query":"Python"}).status_code==200
        assert service.call_args.args[4].action=="catalog_only"
        assert api.post("/sources/sync",json={"query":"anything"}).status_code==200
        assert service.call_args.args[4].action=="sync" and service.call_args.args[0]=="*"


def test_ui_catalog_mode_and_available_window(fixture_search):
    from streamlit.testing.v1 import AppTest
    ui=Path(__file__).resolve().parents[1]/"app/ui/streamlit_app.py"
    test=AppTest.from_file(str(ui),default_timeout=20).run()
    assert next(x for x in test.selectbox if x.label=="Time window").disabled
    next(x for x in test.radio if x.label=="Search mode").set_value("Search existing catalog")
    test.text_area[0].set_value("Synthetic Python SQL engineer")
    next(b for b in test.button if b.label=="Find matched jobs").click().run()
    assert not test.exception
    assert test.session_state.state["discovery"].action=="catalog_only"


def test_source_and_byte_budgets_are_shared_across_requests(tmp_path):
    from app.discovery.http import RetrievalError
    transport,_,session=client(tmp_path,[Response({"jobs":[]})])
    transport.budget.remaining_bytes=1
    with pytest.raises(RetrievalError,match="response_byte_budget"):
        transport.get_json("https://api.lever.co/v0/postings/fixture")
    assert len(session.calls)==1


def test_remotive_attempt_budget_persists_across_process_clients(tmp_path):
    import json,time
    from app.discovery.http import RetrievalError
    transport,_,session=client(tmp_path,[])
    transport._cache_path("last_request:remotive.com").write_text(json.dumps({
        "at":time.time(),"attempts":[time.time()-i for i in (100,90,80,70)]}))
    with pytest.raises(RetrievalError,match="local_daily_request_budget"):
        transport.get_json("https://remotive.com/api/remote-jobs")
    assert not session.calls


@pytest.mark.parametrize("address,allowed",[("127.0.0.1",False),("10.0.0.1",False),("::1",False),("8.8.8.8",True)])
def test_audit_dns_guard_blocks_private_addresses(address,allowed):
    from app.discovery.network_safety import public_target
    resolver=lambda *args,**kwargs:[(2,1,6,"",(address,443))]
    assert public_target("https://example.org/path",resolver) is allowed


def test_duplicate_feed_selection_is_rejected_before_network():
    with pytest.raises(ValueError):
        DiscoveryOptions(free_sources=["jobicy","jobicy"])


def test_jobicy_server_filter_survives_cursor_pagination(tmp_path):
    transport,options,session=client(tmp_path,[Response(status=404),
        Response({"jobs":[],"nextCursor":"next","hasMore":True}),
        Response({"jobs":[],"nextCursor":None,"hasMore":False})])
    source=PublicFeedConnector("jobicy",[])
    source.server_tag="Python engineer"
    source.fetch(transport,options)
    assert all("tag=Python+engineer" in url for url,settings in session.calls if not url.endswith("robots.txt"))
    assert "cursor=next" in session.calls[-1][0]


def test_older_observations_cannot_roll_back_verification(catalog):
    job=posting()
    ingest(catalog,[job],dates.utc_now()+timedelta(days=2))
    checked=catalog.get(job.id).last_verified_at
    ingest(catalog,[job],dates.utc_now())
    assert catalog.get(job.id).last_verified_at==checked


def test_missing_original_dates_have_specific_empty_reason(catalog):
    ingest(catalog,[posting(title="Robotics Engineer")])
    result=catalog.search("Robotics Engineer",[],24,10,DiscoveryOptions(freshness_mode="verified_publication"))
    assert not result and result.statistics["empty_reason"]=="missing_original_publication_dates"


def test_europe_remote_can_qualify_for_germany_without_inventing_country():
    job=posting(location="Europe",workplace_type="remote",remote=True,country_codes=[])
    assert matches(job,"*",["Germany"],24,DiscoveryOptions())
    assert job.country_codes==[]
