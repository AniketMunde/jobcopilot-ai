from app.agents.workflow import run_pipeline
from app.connectors.sample import SampleConnector


def test_pipeline_returns_state(monkeypatch):
    # Unit test should not depend on live external job APIs.
    from app.services import job_search as js

    def fake_search_jobs(query, locations, freshness_hours, max_jobs):
        return SampleConnector().search(query, locations, freshness_hours, max_jobs)

    monkeypatch.setattr(js, "search_jobs", fake_search_jobs)
    # job_search_agent imports search_jobs directly, patch there too.
    import app.agents.job_search_agent as jsa
    monkeypatch.setattr(jsa, "search_jobs", fake_search_jobs)
    monkeypatch.setattr(jsa, "discover_jobs", lambda query, locations, freshness_hours, max_jobs, **kwargs:
                        fake_search_jobs(query, locations, freshness_hours, max_jobs))

    cv = "Python SQL Tableau Power BI Business Analyst Jira Agile 3 years experience dashboard reporting"
    state = run_pipeline(cv, "business analyst data analyst", ["Germany"], 168, 5)
    assert "resume_profile" in state
    assert len(state["matches"]) > 0
    assert state["matches"][0].fit_score >= 0
