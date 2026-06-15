from __future__ import annotations

import hashlib
import re
import requests
from app.connectors.base import JobConnector
from app.core.config import get_settings
from app.models.schemas import JobPosting


class GoogleCSEConnector(JobConnector):
    """Google Programmable Search fallback for real web results. Requires GOOGLE_CSE_API_KEY and GOOGLE_CSE_ID."""

    name = "google_cse"
    endpoint = "https://www.googleapis.com/customsearch/v1"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        settings = get_settings()
        api_key = getattr(settings, "google_cse_api_key", None)
        cse_id = getattr(settings, "google_cse_id", None)
        if not api_key or not cse_id:
            return []

        loc_query = " OR ".join(locations or ["Germany"])
        sites = "site:linkedin.com/jobs OR site:indeed.com OR site:stepstone.de OR site:xing.com/jobs OR site:welcometothejungle.com"
        q = f'({query}) ({loc_query}) ({sites}) "job"'
        date_restrict = "d1" if freshness_hours <= 24 else f"d{max(1, min(10, round(freshness_hours / 24)))}"

        out: list[JobPosting] = []
        start = 1
        while len(out) < max_results and start <= 91:
            params = {
                "key": api_key,
                "cx": cse_id,
                "q": q,
                "num": min(10, max_results - len(out)),
                "start": start,
                "dateRestrict": date_restrict,
            }
            try:
                resp = requests.get(self.endpoint, params=params, timeout=20)
                resp.raise_for_status()
                items = resp.json().get("items", [])
            except Exception:
                break
            if not items:
                break

            for item in items:
                title_raw = item.get("title", "") or ""
                link = item.get("link", "") or ""
                snippet = item.get("snippet", "") or ""
                title, company = self._split_title(title_raw)
                jid = hashlib.sha256((title_raw + link).encode()).hexdigest()[:16]
                out.append(JobPosting(
                    id=jid,
                    title=title,
                    company=company,
                    location=", ".join(locations) if locations else "Europe",
                    country="Europe/Web",
                    url=link,
                    source=self.name,
                    description=snippet,
                    posted_at=None,
                    remote="remote" in f"{title_raw} {snippet}".lower(),
                ))
                if len(out) >= max_results:
                    break
            start += 10
        return out

    @staticmethod
    def _split_title(title_raw: str) -> tuple[str, str]:
        # Common SERP patterns: "Role - Company - LinkedIn" or "Company hiring Role"
        title = re.sub(r"\s*\|.*$", "", title_raw).strip()
        parts = [p.strip() for p in re.split(r"\s+-\s+", title) if p.strip()]
        if len(parts) >= 2:
            return parts[0], parts[1]
        m = re.search(r"(.+?) hiring (.+)", title, flags=re.I)
        if m:
            return m.group(2).strip(), m.group(1).strip()
        return title or "Untitled job", "Unknown"
