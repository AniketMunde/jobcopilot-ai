"""Synthetic offline legacy-ranking and server-side Streamlit timing; no accuracy claims."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="app/data/phase2b_evaluation/workflow_profile.json")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    with tempfile.TemporaryDirectory(prefix="jobcopilot-workflow-profile-") as directory:
        os.environ.update(DATABASE_URL="sqlite:///"+(Path(directory)/"test.db").as_posix(),
            USE_LOCAL_MODELS="false",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",LANGCHAIN_TRACING_V2="false")
        from app.agents import workflow
        import app.agents.job_search_agent as search_agent
        from app.discovery.engine import DiscoveryResults
        from scripts.benchmark_discovery import corpus
        from streamlit.testing.v1 import AppTest
        jobs = corpus(500)
        stages = {}
        def capture(name,original):
            def timed(*args,**kwargs):
                started=perf_counter()
                result=original(*args,**kwargs)
                stages[name]=perf_counter()-started
                return result
            return timed
        for name in ("resume_intelligence_agent","job_search_agent","job_parsing_agent","matching_agent",
                "career_intelligence_agent","market_trend_agent","application_tracker_agent","daily_discovery_agent"):
            setattr(workflow,name,capture(name,getattr(workflow,name)))
        def mocked_source(*args,**kwargs):
            count=kwargs["max_jobs"]
            return DiscoveryResults(jobs[:count],[],{"retrieved":500,"parsed":count,"selected_for_ranking":count},"synthetic",[])
        with patch.object(search_agent,"discover_jobs",mocked_source),patch("requests.sessions.Session.request",side_effect=AssertionError("Offline profile")):
            started=perf_counter()
            state=workflow.run_pipeline("Synthetic profile: Python SQL software engineering, 5 years experience.",
                "Machine Learning Engineer OR Data Scientist",["Germany"],24,40)
            pipeline=perf_counter()-started
            draft_started=perf_counter()
            workflow.run_application_pipeline(state,state["matches"][0].job.id)
            stages["local_draft_generation"]=perf_counter()-draft_started
            ui=Path(__file__).resolve().parents[1]/"app/ui/streamlit_app.py"
            app=AppTest.from_file(str(ui),default_timeout=30)
            app.session_state["state"]=state
            started=perf_counter()
            app.run()
            ui_seconds=perf_counter()-started
            if app.exception:
                raise RuntimeError("AppTest rendering failed")
        from app.core.database import engine
        engine.dispose()
        report={"synthetic":True,"network_forbidden":True,"models_enabled":False,
            "input_records":500,"selected_for_scoring":len(state["jobs"]),"displayed":len(state["matches"]),
            "pipeline_seconds":pipeline,"stages_seconds":stages,"streamlit_apptest_seconds":ui_seconds,
            "ui_scope":"server-side AppTest setup and populated-result render, not browser paint or end-user latency",
            "limits":"Single synthetic execution; existing TF-IDF/calibration only; no relevance/accuracy or before-after speed claim"}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
