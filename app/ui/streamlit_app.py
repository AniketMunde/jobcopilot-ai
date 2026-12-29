from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st
from app.agents.workflow import run_pipeline, run_application_pipeline
from app.services.uploads import extract_cv, UploadError, MAX_CV_BYTES
from app.models.schemas import PipelineRequest
from app.core.database import init_db, SessionLocal
from app.services.tracker import save_application, list_applications
from app.discovery.models import DiscoveryOptions
from app.discovery.registry import load_registry
from app.discovery.engine import discover_jobs

st.set_page_config(page_title="JobCopilot AI", page_icon="🧭", layout="wide")
init_db()

st.title("🧭 JobCopilot AI")
st.caption("Local single-user job search and ranking. Scores are heuristic indices, not hiring probabilities.")
if st.button("Clear CV and analysis"):
    st.session_state.state = None
    st.session_state.manual_cv = ""
    st.session_state.upload_generation = st.session_state.get("upload_generation", 0) + 1

with st.sidebar:
    st.header("Search Settings")
    query = st.text_input("Target roles / keywords", "data analyst OR data engineer OR business analyst")
    locations = st.multiselect("Locations", ["Germany", "Austria", "Netherlands", "Switzerland", "France", "Ireland", "Spain", "Italy", "Europe", "Europe Remote"], default=["Germany", "Europe Remote"])
    freshness_modes = {"Available listings (dates may be unknown)": "available",
                       "Verified original publication": "verified_publication",
                       "Last source publication (may be a repost)": "last_published",
                       "New to this catalog": "new_to_system"}
    freshness_label = st.selectbox("Freshness mode", list(freshness_modes))
    freshness = st.selectbox("Time window",[24,48,72,168,336,720],index=0,
        format_func=lambda x:f"{x} hours" if x<168 else f"{x//24} days",
        disabled=freshness_modes[freshness_label] == "available")
    if freshness_modes[freshness_label] == "available":
        st.caption("All available listings: publication age is unrestricted; dates may be unknown.")
    extra_locations = st.text_input("Required cities (comma separated; narrows selected locations)", "")
    cities = [v.strip() for v in extra_locations.split(",") if v.strip()]
    search_action = st.radio("Search mode",["Refresh and search","Search existing catalog"])
    scope_label = st.radio("Sources",["Official employers","Permitted free sources","Both"])
    source_scope = {"Official employers":"official","Permitted free sources":"free","Both":"both"}[scope_label]
    registry = load_registry()
    employer_names = {employer.id: employer.name + ("" if employer.enabled else " — disabled/restricted") for employer in registry}
    employer_ids = st.multiselect("Target employers", list(employer_names), format_func=employer_names.get,
                                 help="Leave empty to query enabled boards. Selecting a restricted employer does not authorize retrieval.")
    official_only = source_scope == "official"
    include_aggregators = source_scope != "official"
    free_sources = st.multiselect("Free sources",["arbeitnow","remotive","jobicy","wwr"],
        default=["arbeitnow","remotive","jobicy","wwr"],disabled=official_only)
    industries = st.multiselect("Employer industries",sorted({e.industry for e in registry}))
    with st.expander("Additional discovery filters"):
        skills = st.text_input("Required skills (comma separated)", "")
        employment_types = st.multiselect("Employment types", ["Full-time", "Part-time", "Internship", "Contract", "Temporary"])
        workplace_types = st.multiselect("Workplace", ["remote", "hybrid", "onsite"])
        retrieval_limit = st.slider("Candidate retrieval budget",100,5000,500,100)
        considered_limit = st.slider("Maximum catalog candidates considered",500,20000,10000,500)
        scored_limit = st.slider("Maximum candidates scored",10,1000,200,10)
        remote_scope = st.selectbox("Remote eligibility",["any","europe","germany","worldwide","unknown"])
        categories = st.multiselect("Role categories",["research scientist","PhD","working student","internship","graduate","software engineer","data engineer"])
    if st.button("Refresh available sources"):
        sync_options = DiscoveryOptions(action="sync",source_scope=source_scope,employer_ids=employer_ids,
            official_only=official_only,include_aggregators=include_aggregators,free_sources=free_sources,
            industries=industries,retrieval_limit=retrieval_limit,freshness_mode="available")
        try:
            with st.spinner("Synchronizing permitted sources without CV data..."):
                st.session_state.source_sync = discover_jobs("*",[],24,0,sync_options)
        except Exception:
            st.error("Synchronization failed. Check local configuration and source diagnostics.")
    experience_filter = st.selectbox("Experience level", ["Any", "0-2 years", "2-3 years", "3-5 years", "5-8 years", "8+ years"], index=0)
    max_jobs = st.slider("Max jobs to rank/display", 10, 100, 40, 10)
    st.caption(f"{sum(employer.enabled for employer in registry)} enabled employer boards; {len(registry)} investigated. Ashby aggregation is restricted pending partner access. Use OR between role phrases, AND for requirements. The time window applies to dated/new-to-catalog modes.")

uploaded = st.file_uploader("Upload your CV", type=["pdf", "docx", "txt", "md"], key=f"cv_upload_{st.session_state.get('upload_generation', 0)}")
manual_text = st.text_area("Or paste CV text", height=180, placeholder="Paste resume text here...", key="manual_cv", max_chars=100_000)

if st.session_state.get("source_sync") is not None:
    synchronized = st.session_state.source_sync
    with st.expander("Last explicit synchronization",expanded=True):
        st.json(synchronized.statistics)
        st.dataframe(pd.DataFrame(synchronized.diagnostics),hide_index=True)

if "state" not in st.session_state:
    st.session_state.state = None

if st.button("Find matched jobs", type="primary"):
    st.session_state.state = None
    try:
        cv_text = manual_text
        if uploaded is not None:
            if uploaded.size > MAX_CV_BYTES:
                raise UploadError("CV exceeds the 5 MiB limit.", 413)
            cv_text = extract_cv(uploaded.getvalue(), uploaded.name, uploaded.type)
        req = PipelineRequest(cv_text=cv_text, query=query, locations=locations,
                              freshness_hours=freshness, max_jobs=max_jobs, experience_filter=experience_filter,
                              discovery=DiscoveryOptions(employer_ids=employer_ids, official_only=official_only,
                                  action="catalog_only" if search_action == "Search existing catalog" else "refresh_search",
                                  source_scope=source_scope,free_sources=free_sources,industries=industries,
                                  categories=categories,remote_scope=remote_scope,cities=cities,
                                  considered_limit=considered_limit,scored_limit=scored_limit,
                                  include_aggregators=include_aggregators, freshness_mode=freshness_modes[freshness_label],
                                  required_skills=[skill.strip() for skill in skills.split(",") if skill.strip()],
                                  employment_types=employment_types, workplace_types=workplace_types,
                                  retrieval_limit=retrieval_limit))
        with st.spinner("Parsing CV, searching sources and ranking jobs..."):
            st.session_state.state = run_pipeline(req.cv_text, req.query, req.locations,
                req.freshness_hours, req.max_jobs, req.experience_filter, req.discovery)
    except UploadError as exc:
        st.error(str(exc))
    except ValueError:
        st.error("Enter CV text and valid search settings.")
    except Exception:
        st.error("Processing failed. Check source diagnostics and local model setup.")

state = st.session_state.state
if state:
    profile = state["resume_profile"]
    matches = state.get("matches", [])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Skills detected", len(profile.skills))
    c2.metric("Jobs found", len(state.get("jobs", [])))
    c3.metric("Best fit", f"{matches[0].fit_score:.0f}/100" if matches else "No matches")
    c4.metric("Experience", profile.experience_band or "Unknown")

    model_status = state.get("model_status", {})
    statistics = state.get("discovery_statistics", {})
    if statistics:
        if not statistics.get("network_refresh",True):
            st.caption("Catalog-only search: no sources contacted. Source health below is from the last recorded sync.")
        st.caption(f"Configured employers: {len(registry)} | Successfully checked sources: {sum(d.get('status') in {'successful','empty'} for d in state.get('source_diagnostics',[]))}")
        st.json({key:statistics[key] for key in ("catalog_total","accepted_catalog","considered","unique_filtered","selected_for_ranking","displayed","requests","catalog_search_ms","candidate_selection_ms") if key in statistics})
        counters = st.columns(5)
        for column, (label, key) in zip(counters, [("Retrieved", "retrieved"), ("Parsed", "parsed"),
                ("Filtered out", "filtered"), ("Deduplicated", "deduplicated"), ("New to catalog", "new_to_system")]):
            column.metric(label, statistics.get(key, 0))
        if statistics.get("partial"):
            st.warning("Coverage or candidate selection was limited. Inspect source status and the configured record/considered/scored budgets; failures never close missing jobs.")
        if not matches:
            st.info("No matching candidates: " + statistics.get("empty_reason","inspect filters, source restrictions and retrieval budgets") + ". Unknown original dates fail verified-publication mode. A catalog-only search may need an explicit source refresh.")
    with st.expander("Source diagnostics", expanded=True):
        st.dataframe(pd.DataFrame(state.get("source_diagnostics", [])), hide_index=True)
        if state.get("provider_coverage"):
            st.dataframe(pd.DataFrame(state["provider_coverage"]), hide_index=True)
    if model_status:
        st.caption(f"Models: {model_status.get('embedding_model')} + {model_status.get('reranker_model')} | loaded={model_status.get('models_loaded')}")
        if not model_status.get("models_loaded"):
            st.warning(f"Transformer status: {model_status.get('status')}. Using TF-IDF. Install optional model requirements and run `python -m scripts.download_models` to enable transformer scoring; accuracy is unvalidated.")

    career = state.get("career_intelligence", {})
    if career:
        with st.expander("Career Intelligence Agent Output", expanded=True):
            st.markdown("**Recommendation**")
            st.info(career.get("recommendation", ""))
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Top market skills from current jobs**")
                st.dataframe(pd.DataFrame(career.get("top_market_skills", [])), width="stretch", hide_index=True)
            with col_b:
                st.markdown("**Strategic missing skills**")
                st.dataframe(pd.DataFrame(career.get("strategic_missing_skills", [])), width="stretch", hide_index=True)
            st.markdown("**Career track readiness**")
            st.dataframe(pd.DataFrame(career.get("career_track_readiness", [])), width="stretch", hide_index=True)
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
                st.dataframe(pd.DataFrame(market.get("top_skills", [])), width="stretch", hide_index=True)
                st.markdown("**Top locations**")
                st.dataframe(pd.DataFrame(market.get("top_locations", [])), width="stretch", hide_index=True)
            with col_m2:
                st.markdown("**Top companies / source mix**")
                st.dataframe(pd.DataFrame(market.get("top_companies", [])), width="stretch", hide_index=True)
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
                "Fit index": m.fit_score,
                "Title": m.job.title,
                "Company": m.job.company,
                "Location": m.job.location,
                "Source": m.job.source,
                "Matched": ", ".join(m.matched_skills[:5]),
                "Missing": ", ".join(m.missing_skills[:5]),
                "Open Job": m.job.url,
                "Experience": m.job.experience_label,
                "Original publication (UTC)": m.job.original_published_at or m.job.posted_at,
                "Official employer": m.job.employer_verified,
                "Last source publication": m.job.last_published_at,
                "First seen in catalog": m.job.first_seen_at,
                "Last checked": m.job.last_verified_at,
                "Listing status": m.job.listing_status,
                "Job ID": m.job.id,
            })
        df = pd.DataFrame(rows)
        st.subheader("Ranked jobs")
        st.dataframe(
            df,
            width="stretch",
            hide_index=True,
            column_config={"Open Job": st.column_config.LinkColumn("Open Job", display_text="Open")},
        )

        selected = st.selectbox("Select a job for deep analysis", options=[m.job.id for m in matches], format_func=lambda jid: next(m.job.title + " — " + m.job.company for m in matches if m.job.id == jid))
        match = next(m for m in matches if m.job.id == selected)

        st.subheader(f"Deep Match Analysis: {match.job.title} at {match.job.company}")
        if match.job.url:
            st.link_button("Official application" if match.job.employer_verified else "Open source listing", match.job.application_url or match.job.url)
        for observation in match.job.source_observations:
            if observation.get("provider") in {"remotive", "arbeitnow", "jobicy", "wwr"} and observation.get("listing_url"):
                source_name = {"wwr":"We Work Remotely","jobicy":"Jobicy","remotive":"Remotive","arbeitnow":"Arbeitnow"}[observation["provider"]]
                st.link_button("Source: " + source_name, observation["listing_url"])
        if match.job.source == "remotive" or any(o.get("provider") == "remotive" for o in match.job.source_observations):
            st.caption("Remotive source feed is delayed by 24 hours; follow its source listing for current details.")
        if match.job.source == "jobicy" or any(o.get("provider") == "jobicy" for o in match.job.source_observations):
            st.caption("Jobicy's free discovery feed is delayed and limited to its recent seven-day publication window; source publication is not employer-original evidence.")
        a, b, c = st.columns(3)
        a.metric("Overall Fit", f"{match.fit_score:.0f}/100")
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
                st.session_state.state = updated
        drafts = st.session_state.state.get("application_drafts") if st.session_state.state.get("selected_job_id") == selected else None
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
            st.text_area("Cover letter", drafts.cover_letter, height=420, key=f"cover_{selected}")
            st.subheader("LinkedIn Outreach + Follow-up")
            st.text_area("LinkedIn message", drafts.linkedin_message, height=180, key=f"outreach_{selected}")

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
        "Fit index": r.fit_score,
        "Title": r.title,
        "Company": r.company,
        "Location": r.location,
        "Open Job": r.url,
    } for r in records]), width="stretch", hide_index=True, column_config={"Open Job": st.column_config.LinkColumn("Open Job", display_text="Open")})
else:
    st.info("No saved applications yet.")
