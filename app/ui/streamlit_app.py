from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))

import pandas as pd
import streamlit as st
from app.agents.workflow import run_pipeline, run_application_pipeline
from app.services.resume_parser import extract_text_from_file
from app.core.database import init_db, SessionLocal
from app.services.tracker import save_application, list_applications

st.set_page_config(page_title="JobCopilot AI", page_icon="🧭", layout="wide")
init_db()

st.title("🧭 JobCopilot AI")
st.caption("Agentic Job Intelligence Platform for Germany and Europe")

with st.sidebar:
    st.header("Search Settings")
    query = st.text_input("Target roles / keywords", "data analyst OR data engineer OR business analyst")
    locations = st.multiselect("Locations", ["Germany", "Austria", "Netherlands", "Switzerland", "Europe Remote"], default=["Germany", "Europe Remote"])
    freshness = st.selectbox("Freshness", [24, 48, 72, 168], index=0, format_func=lambda x: f"Last {x} hours")
    experience_filter = st.selectbox("Experience level", ["Any", "0-2 years", "2-3 years", "3-5 years", "5-8 years", "8+ years"], index=0)
    max_jobs = st.slider("Max jobs to rank/display", 10, 100, 40, 10)
    st.caption("v5 is quota-safe: it fetches a limited candidate pool, deduplicates, reranks with local models, then displays top matches. Add Adzuna/Jooble keys later for stronger coverage.")

uploaded = st.file_uploader("Upload your CV", type=["pdf", "docx", "txt", "md"])
manual_text = st.text_area("Or paste CV text", height=180, placeholder="Paste resume text here...")

if "state" not in st.session_state:
    st.session_state.state = None

if st.button("Find matched jobs", type="primary"):
    cv_text = manual_text
    if uploaded is not None:
        tmp_dir = Path("app/data/uploads")
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / uploaded.name
        tmp_path.write_bytes(uploaded.getvalue())
        cv_text = extract_text_from_file(tmp_path)
    if not cv_text.strip():
        st.error("Please upload or paste a CV first.")
    else:
        with st.spinner("Running 10-agent workflow: resume intelligence, job discovery, parsing, model matching, career intelligence, tracker, and daily discovery..."):
            st.session_state.state = run_pipeline(cv_text, query, locations, freshness, max_jobs, experience_filter)

state = st.session_state.state
if state:
    profile = state["resume_profile"]
    matches = state.get("matches", [])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Skills detected", len(profile.skills))
    c2.metric("Jobs found", len(state.get("jobs", [])))
    c3.metric("Best fit", f"{matches[0].fit_score:.0f}%" if matches else "0%")
    c4.metric("Experience", profile.experience_band or "Unknown")

    model_status = state.get("model_status", {})
    if model_status:
        st.caption(f"Models: {model_status.get('embedding_model')} + {model_status.get('reranker_model')} | loaded={model_status.get('models_loaded')}")
        if not model_status.get("models_loaded"):
            st.warning("Local transformer models are not loaded yet. The app is using TF-IDF fallback. Run `python -m scripts.download_models` after installing requirements for better accuracy.")

    career = state.get("career_intelligence", {})
    if career:
        with st.expander("Career Intelligence Agent Output", expanded=True):
            st.markdown("**Recommendation**")
            st.info(career.get("recommendation", ""))
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Top market skills from current jobs**")
                st.dataframe(pd.DataFrame(career.get("top_market_skills", [])), use_container_width=True, hide_index=True)
            with col_b:
                st.markdown("**Strategic missing skills**")
                st.dataframe(pd.DataFrame(career.get("strategic_missing_skills", [])), use_container_width=True, hide_index=True)
            st.markdown("**Career track readiness**")
            st.dataframe(pd.DataFrame(career.get("career_track_readiness", [])), use_container_width=True, hide_index=True)
            st.markdown("**Source mix / score distribution**")
            st.json({"source_mix": career.get("source_mix", {}), "score_distribution": career.get("score_distribution", {})})

    market = state.get("market_trends", {})
    if market:
        with st.expander("Market Trend Agent Output", expanded=False):
            m1, m2, m3 = st.columns(3)
            m1.metric("Jobs analyzed", market.get("jobs_analyzed", 0))
            m2.metric("Average fit", f"{market.get('average_fit_score', 0)}%")
            m3.metric("Remote share", f"{market.get('remote_share_pct', 0)}%")
            col_m1, col_m2 = st.columns(2)
            with col_m1:
                st.markdown("**Top skills requested in fetched jobs**")
                st.dataframe(pd.DataFrame(market.get("top_skills", [])), use_container_width=True, hide_index=True)
                st.markdown("**Top locations**")
                st.dataframe(pd.DataFrame(market.get("top_locations", [])), use_container_width=True, hide_index=True)
            with col_m2:
                st.markdown("**Top companies / source mix**")
                st.dataframe(pd.DataFrame(market.get("top_companies", [])), use_container_width=True, hide_index=True)
                st.json({"source_mix": market.get("source_mix", {}), "experience_mix": market.get("experience_mix", {})})
            st.info(market.get("recommendation", ""))

    with st.expander("Resume Intelligence Agent Output", expanded=True):
        r1, r2, r3 = st.columns(3)
        r1.write("**Name**")
        r1.write(profile.name or "Not detected")
        r2.write("**Email**")
        r2.write(profile.email or "Not detected")
        r3.write("**Target Roles**")
        r3.write(", ".join(profile.target_roles) or "Not detected")
        st.markdown("**Detected Skills by Category**")
        st.json(profile.skill_categories)
        st.markdown("**Top quantified / action achievements detected**")
        st.write(profile.achievements[:8] or "No quantified achievements detected. Add metrics where truthful.")
        show_raw_profile = st.checkbox("Show raw parsed profile JSON", value=False)
        if show_raw_profile:
            st.json(profile.model_dump())

    if matches:
        rows = []
        for m in matches:
            rows.append({
                "Fit %": m.fit_score,
                "Title": m.job.title,
                "Company": m.job.company,
                "Location": m.job.location,
                "Source": m.job.source,
                "Matched": ", ".join(m.matched_skills[:5]),
                "Missing": ", ".join(m.missing_skills[:5]),
                "Open Job": m.job.url,
                "Experience": m.job.country.split("Experience: ")[-1] if "Experience:" in m.job.country else "Unknown",
                "Job ID": m.job.id,
            })
        df = pd.DataFrame(rows)
        st.subheader("Ranked fresh jobs")
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={"Open Job": st.column_config.LinkColumn("Open Job", display_text="Open")},
        )

        selected = st.selectbox("Select a job for deep analysis", options=[m.job.id for m in matches], format_func=lambda jid: next(m.job.title + " — " + m.job.company for m in matches if m.job.id == jid))
        match = next(m for m in matches if m.job.id == selected)

        st.subheader(f"Deep Match Analysis: {match.job.title} at {match.job.company}")
        if match.job.url:
            st.markdown(f"[Open original job posting]({match.job.url})")
        a, b, c = st.columns(3)
        a.metric("Overall Fit", f"{match.fit_score:.0f}%")
        b.metric("Skill Score", f"{match.skill_score:.0f}%")
        c.metric("Semantic Score", f"{match.semantic_score:.0f}%")
        st.write(match.explanation)

        col1, col2, col3 = st.columns(3)
        col1.success("Matched: " + (", ".join(match.matched_skills) or "None"))
        col2.warning("Weak: " + (", ".join(match.weak_skills) or "None"))
        col3.error("Missing: " + (", ".join(match.missing_skills) or "None"))

        st.markdown("**Job description preview**")
        st.write(match.job.description[:1500] + ("..." if len(match.job.description) > 1500 else ""))

        if st.button("Generate tailored suggestions and drafts"):
            with st.spinner("Running resume optimization and application agents..."):
                updated = run_application_pipeline(state, selected)
                drafts = updated.get("application_drafts")
                if drafts:
                    st.subheader("Resume Optimization Suggestions")
                    for s in drafts.resume_suggestions:
                        with st.container(border=True):
                            st.markdown(f"**{s.section}** — {s.confidence} confidence")
                            st.markdown("Current")
                            st.code(s.current_text)
                            st.markdown("Suggested")
                            st.code(s.suggested_text)
                            st.caption(s.reason)
                    st.subheader("Structured Cover Letter Draft")
                    st.caption("Format: opening → education → recent experience → JD skill match → company motivation → closing.")
                    st.text_area("Cover letter", drafts.cover_letter, height=420)
                    st.subheader("LinkedIn Outreach + Follow-up")
                    st.text_area("LinkedIn message", drafts.linkedin_message, height=180)

        if st.button("Save selected job to tracker"):
            db = SessionLocal()
            try:
                record = save_application(db, match)
                st.success(f"Saved to tracker with ID {record.id}")
            finally:
                db.close()

st.divider()
st.subheader("Application Tracker")
with SessionLocal() as db:
    records = list_applications(db)
if records:
    st.dataframe(pd.DataFrame([{
        "Created": r.created_at,
        "Status": r.status,
        "Fit %": r.fit_score,
        "Title": r.title,
        "Company": r.company,
        "Location": r.location,
        "Open Job": r.url,
    } for r in records]), use_container_width=True, hide_index=True, column_config={"Open Job": st.column_config.LinkColumn("Open Job", display_text="Open")})
else:
    st.info("No saved applications yet.")
