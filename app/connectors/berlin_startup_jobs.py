from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone


from app.connectors.base import JobConnector
from app.models.schemas import JobPosting
from app.utils.datetime_utils import is_fresh
import requests


class BerlinStartupJobsConnector(JobConnector):
    """Public Berlin Startup Jobs connector.

    Uses public RSS feeds with bounded HTTP timeouts. Errors propagate to source diagnostics.
    """

    name = "berlin_startup_jobs"
    rss_urls = [
        "https://berlinstartupjobs.com/skill-areas/data-science/feed/",
        "https://berlinstartupjobs.com/skill-areas/python/feed/",
        "https://berlinstartupjobs.com/skill-areas/business-intelligence/feed/",
    ]

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=freshness_hours)
        q_terms = [t.lower() for t in re.findall(r"[A-Za-z][A-Za-z+.#-]{2,}", query) if t.lower() not in {"or", "and", "the"}]
        out: list[JobPosting] = []
        seen: set[str] = set()
        for url in self.rss_urls:
            try:
                import feedparser
                from bs4 import BeautifulSoup
                response = requests.get(url, timeout=20)
                response.raise_for_status()
                feed = feedparser.parse(response.content)
                if feed.bozo:
                    raise ValueError("Malformed source feed")
            except Exception:
                raise
            for e in feed.entries:
                title = getattr(e, "title", "") or ""
                link = getattr(e, "link", "") or ""
                summary = BeautifulSoup(getattr(e, "summary", "") or "", "html.parser").get_text(" ", strip=True)
                hay = f"{title} {summary}".lower()
                if q_terms and not any(t in hay for t in q_terms):
                    continue
                posted = None
                if getattr(e, "published_parsed", None):
                    posted = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
                    if posted < cutoff:
                        continue
                if not is_fresh(posted, freshness_hours):
                    continue
                key = hashlib.sha256((title + link).encode()).hexdigest()[:16]
                if key in seen:
                    continue
                seen.add(key)
                out.append(JobPosting(
                    id=key,
                    title=title,
                    company=self._guess_company(title),
                    location="Berlin, Germany",
                    country="Germany",
                    url=link,
                    source=self.name,
                    description=summary,
                    posted_at=posted,
                    remote="remote" in hay,
                    salary=None,
                ))
                if len(out) >= max_results:
                    return out
        return out

    @staticmethod
    def _guess_company(title: str) -> str:
        # Many RSS titles look like "Role at Company" or "Company: Role".
        if " at " in title:
            return title.rsplit(" at ", 1)[-1].strip()
        if ":" in title:
            return title.split(":", 1)[0].strip()
        return "Unknown"
