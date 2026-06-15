from __future__ import annotations
import json
from pathlib import Path
from app.agents.workflow import run_pipeline
from app.services.resume_parser import extract_text_from_file

CV_PATH = Path("samples/sample_cv.txt")
OUT_DIR = Path("app/data/daily_reports")
OUT_DIR.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    cv_text = extract_text_from_file(CV_PATH) if CV_PATH.exists() else CV_PATH.read_text(encoding="utf-8")
    state = run_pipeline(cv_text, "data engineer OR data analyst OR machine learning engineer", ["Germany", "Europe Remote"], 24, 50)
    report = {
        "daily_report": state.get("daily_report", {}),
        "career_intelligence": state.get("career_intelligence", {}),
        "top_matches": [
            {
                "fit": m.fit_score,
                "title": m.job.title,
                "company": m.job.company,
                "url": m.job.url,
                "source": m.job.source,
            }
            for m in state.get("matches", [])[:20]
        ],
    }
    out = OUT_DIR / "latest_daily_report.json"
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"Saved {out}")
