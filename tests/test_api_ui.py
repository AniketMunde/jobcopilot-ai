from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(fixture_search):
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1",1234)) as c:
        yield c


def payload():
    return {"cv_text":"Python SQL 3 years experience", "query":"Python","locations":["Germany"],"max_jobs":10}


def test_api_health_analysis_drafts_save_list(client, fixture_search):
    assert client.get("/health").json()["status"] == "ok"
    response=client.post("/analyze-text",json=payload())
    assert response.status_code == 200
    assert response.json()["source_diagnostics"][0]["status"] == "successful"
    assert response.json()["matches"][0]["job"]["id"] == fixture_search.id
    draft=client.post("/drafts/"+fixture_search.id,json=payload())
    assert draft.status_code == 200 and draft.json()["cover_letter"]
    saved=client.post("/save/"+fixture_search.id,json=payload())
    assert saved.status_code == 200
    assert any(r["id"] == saved.json()["id"] for r in client.get("/applications").json())
    for route in ("drafts","save"):
        assert client.post("/"+route+"/absent",json=payload()).status_code == 404


def test_api_file_success_bad_type_oversize_and_validation(client):
    from app.services.uploads import MAX_CV_BYTES
    result=client.post("/analyze-file",files={"file":("../../cv.txt",b"Python SQL","text/plain")})
    assert result.status_code == 200
    assert client.post("/analyze-file",files={"file":("cv.exe",b"data")}).status_code == 415
    assert client.post("/analyze-file",files={"file":("cv.txt",b"x"*(MAX_CV_BYTES+1),"text/plain")}).status_code == 413
    assert client.post("/analyze-file",files={"file":("cv.txt",b"Python","text/plain")},data={"max_jobs":"0"}).status_code == 422
    invalid=payload() | {"max_jobs":0,"cv_text":"PRIVATE CV CONTENT"}
    result=client.post("/analyze-text",json=invalid)
    assert result.status_code == 422
    assert "PRIVATE CV CONTENT" not in result.text
    # Invalid numeric form fields must not echo any CV text.
    result=client.post("/analyze-file",files={"file":("cv.txt",b"private","text/plain")},data={"max_jobs":"PRIVATE CV CONTENT"})
    assert result.status_code == 422
    assert "PRIVATE CV CONTENT" not in result.text


def test_loopback_host_origin_and_forwarded_headers(client):
    assert client.get("/health",headers={"host":"[invalid"}).status_code == 403
    assert client.get("/health",headers={"host":"attacker@localhost"}).status_code == 403
    assert client.get("/applications",headers={"host":"public.example.org"}).status_code == 403
    assert client.get("/health",headers={"origin":"https://hostile.example.org"}).status_code == 403
    assert client.get("/health",headers={"origin":"http://127.0.0.1:9999"}).status_code == 403
    assert client.get("/health",headers={"origin":"http://127.0.0.1"}).status_code == 200
    with TestClient(app,base_url="http://127.0.0.1",client=("203.0.113.8",1234)) as external:
        assert external.get("/applications",headers={"x-forwarded-for":"127.0.0.1"}).status_code == 403


def test_streamed_request_size_bound_before_parsing(client):
    def chunks():
        for _ in range(7):
            yield b"x"*1024*1024
    response=client.post("/analyze-file",content=chunks(),headers={"content-type":"multipart/form-data; boundary=fixture"})
    assert response.status_code == 413


def test_api_parser_error_does_not_log_private_cv(client,monkeypatch,caplog):
    import app.main as main
    from app.services.uploads import UploadError
    def broken(*args):
        raise UploadError("CV could not be read.")
    monkeypatch.setattr(main,"extract_cv",broken)
    response=client.post("/analyze-file",files={"file":("cv.pdf",b"%PDF- PRIVATE CV CONTENT","application/pdf")})
    assert response.status_code == 422
    assert "PRIVATE CV CONTENT" not in response.text+caplog.text


def test_api_processing_failure_is_sanitized(client,monkeypatch,caplog):
    import app.main as main
    def broken(*args):
        raise RuntimeError("PRIVATE CV CONTENT")
    monkeypatch.setattr(main,"run_pipeline",broken)
    response=client.post("/analyze-text",json=payload())
    assert response.status_code == 500
    assert "PRIVATE CV CONTENT" not in response.text+caplog.text


def test_streamlit_workflow_and_draft_persistence(fixture_search):
    from streamlit.testing.v1 import AppTest
    ui=Path(__file__).resolve().parents[1]/"app"/"ui"/"streamlit_app.py"
    test=AppTest.from_file(str(ui),default_timeout=20).run()
    assert not test.exception
    test.text_area[0].set_value("Python SQL 3 years experience")
    test.text_input[0].set_value("Python")
    next(b for b in test.button if b.label=="Find matched jobs").click().run()
    assert not test.exception
    assert test.session_state.state["matches"]
    next(b for b in test.button if b.label=="Generate tailored suggestions and drafts").click().run()
    assert not test.exception
    assert any(a.label=="Cover letter" for a in test.text_area)
    test.run()
    assert not test.exception
    assert any(a.label=="Cover letter" for a in test.text_area)
    next(b for b in test.button if b.label=="Save selected job to tracker").click().run()
    assert not test.exception
    next(b for b in test.button if b.label=="Clear CV and analysis").click().run()
    assert not test.exception
    assert test.session_state.state is None
    assert test.text_area[0].value == ""
