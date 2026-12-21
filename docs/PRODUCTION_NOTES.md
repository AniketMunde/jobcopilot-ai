> Historical Phase 1/source notes. For the current employer-first implementation and restrictions, use [README](../README.md), [architecture](ARCHITECTURE.md) and [Phase 2 source matrix](sources/SOURCE_CAPABILITY_MATRIX.md). Legacy connector presence does not establish current retrieval permission.

# Local deployment and privacy limits

Phase 1 supports a single trusted user on a local computer. Do not expose Streamlit or FastAPI publicly. There is no login, API token, tenant ID, row ownership, encrypted database or cross-user isolation.

Run from the root with Streamlit's checked-in loopback/CSRF configuration. Run Uvicorn with `--host 127.0.0.1 --no-proxy-headers --no-access-log`. A reverse proxy/tunnel can turn remote clients into apparently local clients and is unsupported.

API peer/Host/Origin checks reduce accidental exposure and browser-origin attacks. They do not authenticate local processes or protect data from another user who can read the working directory. Keep .env, SQLite, Hugging Face caches and any report files private using OS permissions. Do not deploy from a publicly shared folder.

Uploaded CV binary files are temporary and removed on handled success/failure paths. TXT/MD parse in memory. Parsed text remains in UI session state or the API response. Normal exception logging excludes CV text. Native parser crashes, forced process termination, OS crashes, memory dumps and antivirus behavior are outside the cleanup guarantee; parsing is not sandboxed and uploads are not malware-scanned.

Legacy ignored files under app/data/uploads may predate this patch; no personal files were deleted during the audit. Review and remove those locally. They must never be added to Git or served as static files. The application adds no upload-serving route.

The SQLite tracker stores one shared collection of job details, status, score, notes and UTC timestamps, with no CV text column. Current UI/API expose save/list only. Repeated saves are not idempotent. Daily report JSON contains job summaries and career output; review it before sharing.

Model download is an explicit opt-in network operation. Runtime model loading uses local cache only. Optional LLM/environment fields do not implement a remote writing backend. Connector calls send search parameters/credentials, not CV content.

Known dependency advisories remain. See [the evidence and prioritized debt](audits/PHASE1_BASELINE.md). Public deployment requires a separately designed authentication/isolation boundary and dependency/security review; Phase 1 does not authorize or implement that deployment.

No auto-application, recruiter messaging, email sending or ATS integrations are included.
