# Synchronize, search, select, score

The existing FastAPI/Streamlit/SQLite/local-model architecture is preserved. Phase 2B introduces explicit stage boundaries rather than a new database or service.

1. **Synchronize:** `POST /sources/sync`, or the UI refresh button, performs bounded permitted reads without a CV and persists normalized records/observations/versions/source diagnostics. No ranking is required. `POST /discover` retains refresh-and-search compatibility.
2. **Catalog search:** `POST /catalog/search`, `action="catalog_only"` or `Catalog.search` reads local data without a source client/request. Query, source, employer, industry, location, employment, workplace, category, experience and freshness filters apply. The UI identifies persisted health as the last sync, not a request made by this search.
3. **Candidate selection:** examine the configured catalog pool, retain exact eligible matches, then prefer title-phrase evidence and round-robin employers within equal evidence tiers. Stable IDs break ties. Publication date is not the final candidate-selection rule. The pool may exceed the display count. This is lightweight lexical retrieval, not validated AI relevance.
4. **Existing ranking:** requirement extraction and unchanged TF-IDF/optional local-model scoring operate on the selected pool. Final sorting/display caps apply afterward. No weights, floors, calibration, model or training were changed.

## SQLite extension and migration

The additive `catalog_search_documents` table stores a case-folded title/description projection, provider/employer/status, original/last publication, first-seen and payload hash. Indexes cover status/publication and employer/provider. It does not contain CV/query data. Source observations are fetched in batches; per-record SELECT/flush loops and unchanged-document rewrites were removed. Observation/version semantics and existing application rows remain tested.

Startup / `python -m scripts.init_db` creates missing auxiliary tables/indexes and backfills missing/outdated projections in bounded 500-row batches. No catalog/tracker columns are dropped or rewritten. Catalog schema v1 remains compatible; future unsupported catalog versions still reject startup. The auxiliary projection is updated in the same transaction as the job/status changes. Existing application backups/rollback instructions in README still apply; stop servers before maintenance. Development only used temporary/evaluation databases.

Coarse SQL uses parameterized `instr` phrase/alias conditions plus indexed structural/date filters. Python then checks whole boundaries, punctuation, strict eligibility and the exact freshness predicate. This avoids SQL/FTS tokenization becoming the final truth for C++, German compounds, aliases or remote eligibility. `considered_limit` is a stable explicit scan cap; if exceeded, partial coverage is visible. It is not an exhaustive search guarantee for arbitrarily large catalogs.

SQLite FTS5 was investigated with `sqlite_compileoption_used('ENABLE_FTS5')`. The local build supports it, but the measured portable projection met the selective-query target without an FTS dependency or divergent tokenizer semantics. FTS5 is therefore not required; the same implementation works when the extension is absent. Full wildcard search is measured separately and exceeds the proposed one-second p95 goal. No blanket subsecond search claim is made.

## Eligibility and freshness

OR alternatives of AND phrases and explicit bilingual aliases remain the query grammar. Skills use whole boundaries. Source country labels/codes and selected city aliases are normalized only when explicit: Munich does not manufacture Germany, nor does a company's location. Legacy `locations` are OR alternatives; separate `countries` and `cities` constraints form a conjunction. Remote worldwide, Europe, Germany, unknown and hybrid remain distinct; generic remote is not Europe eligibility. Region evidence is not work authorization.

Available mode ignores publication age and disables the UI time-window control. Verified original excludes missing/future dates; last source publication and new-to-system use separate fields. Windows 24/48/72 hours, 7/14/30 days and all available are exposed. UTC/Berlin/DST boundaries and restart/cache behavior are regressed. Source-update and first-seen times never become publication evidence. Expiry is excluded when explicitly known.

SQL/date/considered counts and exact eligible/selected/displayed counts are labeled separately. The live evaluator also performs an available-mode comparison to provide a location-eligible denominator before a date-window restriction. Empty reasons distinguish an empty catalog, no query/source candidates, absent original dates, no dates in the window and remaining strict filters. A capped pool is never presented as full market coverage.

No automatic scheduler, public multiuser authentication, external submission, recruiter messaging or new ranking research is introduced. CPU/network timing, HTTP processing, HTML normalization, database work, selection, legacy scoring and server-side AppTest rendering have separate evidence and scope limits.
