> Historical version notes. These claims are not Phase 1 audit evidence and may be superseded. See [the current audit](audits/PHASE1_BASELINE.md), [architecture](ARCHITECTURE.md) and [scoring limitations](SCORING.md).

# JobCopilot AI v5 Release Notes

## What changed in v5

v5 focuses on product quality rather than only agent count.

### Job discovery
- Keeps Adzuna, Jooble, Arbeitnow, Remotive, and optional Google CSE connectors.
- Adds Berlin Startup Jobs public connector.
- Keeps Google CSE optional because some Google projects no longer have access to Custom Search JSON API.
- Uses quota-safe candidate collection: fetch a limited pool, deduplicate, parse, rank, and display only the requested max jobs.

### Model-based matching
- Uses `BAAI/bge-small-en-v1.5` for local semantic matching when installed.
- Uses `cross-encoder/ms-marco-MiniLM-L-6-v2` for reranking when installed.
- Falls back to TF-IDF if local models are not downloaded, so the app still runs on Windows.

### Agents
Current workflow:
1. Resume Intelligence Agent
2. Job Discovery Agent
3. Job Parsing Agent
4. Hybrid Matching Agent
5. Career Intelligence Agent
6. Market Trend Agent
7. Application Tracker Agent
8. Daily Discovery Agent
9. Gap Analysis Agent
10. Resume Optimization Agent
11. Cover Letter / Outreach Agent

### Writing quality
Cover letters now follow this structure:
1. Opening
2. Education
3. Recent experience
4. JD skill match
5. Company motivation
6. Closing

Resume suggestions now show:
- Section name
- Existing text
- Suggested replacement
- Why this change matters
- Confidence level

LinkedIn output now includes:
- Initial recruiter message
- 3-5 day follow-up message

### UI improvements
- Clickable job URLs.
- Experience-level filtering.
- Market Trend Agent dashboard.
- Clear source/matching status messages.

## Production notes
This is a strong local production-style MVP. Before a real public launch, add authentication, GDPR consent flows, encrypted document storage, monitoring, rate limits, paid source integrations, and cloud deployment.
