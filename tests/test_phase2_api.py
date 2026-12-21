from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.discovery.catalog import Catalog
from app.discovery.engine import DiscoveryResults
from tests.test_phase2_catalog import posting, ingest


@pytest.fixture
def api(tmp_path, monkeypatch):
    import app.main as main
    bind = create_engine("sqlite:///"+(tmp_path/"catalog.db").as_posix(), connect_args={"check_same_thread":False})
    catalog = Catalog(bind)
    monkeypatch.setattr(main,"Catalog",lambda: catalog)
    with TestClient(main.app,base_url="http://127.0.0.1",client=("127.0.0.1",1234)) as client:
        yield client, catalog
    bind.dispose()


def test_catalog_draft_and_save_do_not_repeat_discovery(api,monkeypatch):
    import app.main as main
    client,catalog = api
    job = posting()
    ingest(catalog,[job])
    forbidden = Mock(side_effect=AssertionError("Must not repeat live discovery"))
    monkeypatch.setattr(main,"run_pipeline",forbidden)
    request = {"cv_text":"Python SQL engineer with 3 years experience", "query":"irrelevant"}
    assert client.get("/catalog/jobs/"+job.id).json()["id"] == job.id
    draft = client.post("/drafts/"+job.id,json=request)
    assert draft.status_code == 200 and draft.json()["cover_letter"]
    saved = client.post("/save/"+job.id,json=request)
    assert saved.status_code == 200
    assert any(row["id"] == saved.json()["id"] for row in client.get("/applications").json())
    for route in ("drafts","save"):
        assert client.post(f"/{route}/job_missing",json=request).status_code == 404
    forbidden.assert_not_called()


def test_discovery_api_preserves_diagnostics_and_bounds(api,monkeypatch):
    import app.main as main
    client,_ = api
    result = DiscoveryResults([posting()],[],{"retrieved":1,"displayed":1},"run_fixture",[])
    discover = Mock(return_value=result)
    monkeypatch.setattr(main,"discover_jobs",discover)
    response = client.post("/discover",json={"query":"Python", "options":{"freshness_mode":"available"}})
    assert response.status_code == 200
    assert response.json()["run_id"] == "run_fixture"
    assert response.json()["statistics"]["retrieved"] == 1
    assert discover.call_args.args[4].official_only
    assert client.get("/catalog/jobs?limit=101").status_code == 422
    assert client.get("/catalog/runs?limit=51").status_code == 422
    assert client.get("/catalog/jobs/job_missing").status_code == 404
    assert client.get("/catalog/runs").status_code == 200
    assert len(client.get("/catalog/employers").json()) >= 40
    private = client.post("/discover",json={"cv_text":"PRIVATE CV CONTENT"})
    assert private.status_code == 422 and "PRIVATE CV CONTENT" not in private.text
    discover.side_effect = ValueError("bad query")
    assert client.post("/discover",json={"query":"Python AND"}).status_code == 422


def test_streamlit_discovery_controls_reach_pipeline(fixture_search):
    from streamlit.testing.v1 import AppTest
    ui = Path(__file__).resolve().parents[1]/"app/ui/streamlit_app.py"
    test = AppTest.from_file(str(ui),default_timeout=20).run()
    test.text_area[0].set_value("Python SQL 3 years experience")
    next(widget for widget in test.selectbox if widget.label == "Freshness mode").select("New to this catalog")
    next(widget for widget in test.multiselect if widget.label == "Target employers").select("anthropic")
    next(widget for widget in test.multiselect if widget.label == "Workplace").select("hybrid")
    next(button for button in test.button if button.label == "Find matched jobs").click().run()
    assert not test.exception
    options = test.session_state.state["discovery"]
    assert options.employer_ids == ["anthropic"] and options.freshness_mode == "new_to_system"
    assert options.workplace_types == ["hybrid"]


def test_live_validation_requires_explicit_opt_in(monkeypatch):
    from scripts.validate_live import main
    monkeypatch.setattr("sys.argv",["validate_live"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
