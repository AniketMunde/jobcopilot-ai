from __future__ import annotations

import hashlib
import html
import re
import requests
from app.connectors.base import JobConnector
from app.core.config import get_settings
from app.models.schemas import JobPosting
from app.utils.datetime_utils import parse_datetime, is_fresh


def clean(text: str | None) -> str:
    text = text or ""
    return html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()


class JoobleConnector(JobConnector):
    """Real job search through Jooble API. Requires JOOBLE_API_KEY."""

    name = "jooble"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        settings = get_settings()
        if not settings.jooble_api_key:
            return []

        out: list[JobPosting] = []
        for loc in locations or ["Germany"]:
            payload = {
                "keywords": query.replace(" OR ", " "),
                "location": loc.replace("Europe Remote", "Europe"),
                "page": 1,
            }
            try:
                resp = requests.post(f"https://jooble.org/api/{settings.jooble_api_key}", json=payload, timeout=25)
                resp.raise_for_status()
                jobs = resp.json().get("jobs", [])
            except Exception:
                continue

            for item in jobs:
                posted = parse_datetime(item.get("updated") or item.get("date"))
                if not is_fresh(posted, freshness_hours):
                    continue
                title = item.get("title", "") or ""
                company = item.get("company", "") or ""
                link = item.get("link", "") or ""
                jid = hashlib.sha256((title + company + link).encode()).hexdigest()[:16]
                out.append(JobPosting(
                    id=jid,
                    title=title,
                    company=company,
                    location=item.get("location", loc) or loc,
                    country=loc,
                    url=link,
                    source=self.name,
                    description=clean(item.get("snippet")),
                    posted_at=posted,
                    remote="remote" in f"{title} {item.get('location', '')}".lower(),
                    salary=item.get("salary"),
                ))
                if len(out) >= max_results:
                    return out
        return out
