# JobCopilot AI v5

Agentic Job Intelligence Platform for Germany and Europe.

Upload a CV, discover fresh jobs, rank them by fit, inspect gaps, generate structured cover letters, rewrite resume bullets, create LinkedIn outreach, and track applications.

## Main stack

- Streamlit UI
- FastAPI backend
- LangGraph-compatible agent workflow
- SQLite local tracker
- `BAAI/bge-small-en-v1.5` embeddings
- `cross-encoder/ms-marco-MiniLM-L-6-v2` reranking
- Adzuna, Jooble, Arbeitnow, Remotive, Berlin Startup Jobs, optional Google CSE

## Windows setup

```powershell
cd jobcopilot_ai
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

Download local models for better accuracy:

```powershell
python -m scripts.download_models
```

Run Streamlit:

```powershell
$env:PYTHONPATH="."
python -m streamlit run app\ui\streamlit_app.py
```

Open:

```text
http://localhost:8501
```

## API keys

The app works without paid keys, but coverage improves with APIs.

Create `.env` from `.env.example`:

```powershell
copy .env.example .env
```

Optional keys:

```env
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
JOOBLE_API_KEY=
GOOGLE_CSE_API_KEY=
GOOGLE_CSE_ID=
```

Google CSE is optional. If your Google project returns `403: This project does not have access to Custom Search JSON API`, leave it empty and use Adzuna + Jooble + public sources.

## What max jobs means

`Max jobs to rank/display` does not mean the system scrapes thousands of jobs. v5 fetches a limited candidate pool from enabled sources, deduplicates results, filters by freshness where available, parses the job descriptions, reranks with local models, and displays the top results.

## Tests

```powershell
$env:PYTHONPATH="."
pytest -q
```

Verified package state:

```text
pytest: passed
compile check: passed
```

## Production readiness

This is a production-style local MVP suitable for demos, GitHub, and interview discussion. For public startup launch, add login, GDPR consent, encrypted CV storage, user accounts, cloud deployment, monitoring, rate limits, paid source APIs, and billing.

## v5.2 quality update

This version improves production-quality behavior in the areas discovered during UI testing:

- Stronger Resume Intelligence Agent: email/name/role detection, AI/LLM/Data/BA career inference, experience-band detection, and richer skill taxonomy.
- Improved hybrid matching: interpretable score using skills, role alignment, experience, cross-encoder reranking, embedding similarity, and education fit.
- Better Career Intelligence Agent: career-track readiness, strategic skill gaps, source mix, and stronger AI/data/cloud skill prioritization.
- Improved Market Trend Agent: top skills, skill categories, companies, locations, source mix, experience mix, and remote share.
- Structured application writing: cover letters follow opening → education → recent experience → JD skill match → company motivation → closing.
- Resume optimization now returns current bullet/section → suggested rewrite → reason.
- LinkedIn outreach now includes recruiter message, hiring-manager message, and follow-up message.
- Streamlit UI includes the v5.1 nested-expander fix and displays career-track readiness.

Validation performed:

```bash
python -m compileall -q app tests
pytest -q
```

Expected result:

```text
2 passed
```
