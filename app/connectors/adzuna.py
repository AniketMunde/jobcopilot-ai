from __future__ import annotations

import hashlib
import html
import re
import requests
from app.connectors.base import JobConnector
from app.core.config import get_settings
from app.models.schemas import JobPosting
from app.utils.datetime_utils import parse_datetime, is_fresh

COUNTRY_MAP = {
    "germany": "de",
    "austria": "at",
    "netherlands": "nl",
    "switzerland": "ch",
    "france": "fr",
    "spain": "es",
    "italy": "it",
    "united kingdom": "gb",
    "uk": "gb",
}


def clean_html(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


class AdzunaConnector(JobConnector):
    """Real job search through Adzuna API. Requires ADZUNA_APP_ID and ADZUNA_APP_KEY."""

    name = "adzuna"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        settings = get_settings()
        if not settings.adzuna_app_id or not settings.adzuna_app_key:
            return []

        countries: list[str] = []
        for loc in locations or ["Germany"]:
            key = loc.lower().replace("europe remote", "germany").strip()
            if key in COUNTRY_MAP:
                countries.append(COUNTRY_MAP[key])
        if not countries:
            countries = ["de"]

        out: list[JobPosting] = []
        per_country = max(1, max_results // max(1, len(countries)))
        for country in countries:
            url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
            params = {
                "app_id": settings.adzuna_app_id,
                "app_key": settings.adzuna_app_key,
                "what": query.replace(" OR ", " "),
                "results_per_page": min(50, per_country),
                "sort_by": "date",
                "content-type": "application/json",
            }
            try:
                resp = requests.get(url, params=params, timeout=25)
                resp.raise_for_status()
                results = resp.json().get("results", [])
            except Exception:
                continue

            for item in results:
                posted = parse_datetime(item.get("created"))
                if not is_fresh(posted, freshness_hours):
                    continue
                title = item.get("title", "") or ""
                company = (item.get("company") or {}).get("display_name", "")
                redirect_url = item.get("redirect_url", "") or ""
                jid = hashlib.sha256((title + company + redirect_url).encode()).hexdigest()[:16]
                location = (item.get("location") or {}).get("display_name", "") or country.upper()
                salary = None
                if item.get("salary_min") or item.get("salary_max"):
                    salary = f"{item.get('salary_min') or ''} - {item.get('salary_max') or ''}".strip(" -")
                out.append(JobPosting(
                    id=jid,
                    title=title,
                    company=company,
                    location=location,
                    country=country.upper(),
                    url=redirect_url,
                    source=self.name,
                    description=clean_html(item.get("description")),
                    posted_at=posted,
                    remote="remote" in f"{title} {location}".lower(),
                    salary=salary,
                ))
                if len(out) >= max_results:
                    return out
        return out
