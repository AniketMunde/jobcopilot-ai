# Real-Time Job Source Strategy

This project now supports a layered production-safe connector strategy.

## Enabled without API keys

- `arbeitnow`: Germany-focused public API
- `remotive`: remote jobs public API

These are real live sources, but their coverage is limited. They are useful for local demos and development.

## Production recommended sources

### 1. Adzuna API
Best first paid/free-key integration for Europe job search.

Add to `.env`:

```env
ADZUNA_APP_ID=your_id
ADZUNA_APP_KEY=your_key
```

Supported in this project:

- Germany
- Austria
- Netherlands
- Switzerland
- France
- Spain
- Italy
- UK
- date sorted results
- salary fields when available

### 2. Jooble API
Good wide job-board aggregation option.

Add to `.env`:

```env
JOOBLE_API_KEY=your_key
```

### 3. Google Programmable Search / Google CSE
Use this for web search over LinkedIn, Indeed, StepStone, Xing, Welcome to the Jungle, etc.

Add to `.env`:

```env
GOOGLE_CSE_API_KEY=your_google_api_key
GOOGLE_CSE_ID=your_programmable_search_engine_id
```

This does not scrape LinkedIn/Indeed directly. It retrieves Google search results through Google's API.

## Why direct LinkedIn/Indeed scraping is not included

Directly scraping LinkedIn or Indeed is fragile and can violate platform rules. A production app should use:

- official APIs if available
- licensed job data providers
- SerpAPI / BrightData / Apify actors
- Google Programmable Search
- user-authorized browser automation only where legally allowed

## Freshness filter

The app supports:

- 24 hours
- 48 hours
- 72 hours
- 7 days

For sources with exact post dates, jobs are filtered precisely. For Google CSE results, Google `dateRestrict` is used, but exact posting timestamps are not always available in search snippets.
