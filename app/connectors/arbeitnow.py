from __future__ import annotations

import hashlib
import requests
from app.connectors.base import JobConnector
from app.models.schemas import JobPosting
from app.utils.datetime_utils import parse_datetime, is_fresh


class ArbeitnowConnector(JobConnector):
    name = "arbeitnow"
    endpoint = "https://www.arbeitnow.com/api/job-board-api"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        try:
            resp = requests.get(self.endpoint, timeout=20)
            resp.raise_for_status()
            data = resp.json().get("data", [])
        except Exception:
            return []

        terms = [t.strip().lower() for t in query.replace("OR", " ").replace("AND", " ").split() if len(t.strip()) > 2]
        out: list[JobPosting] = []
        for item in data:
            posted = parse_datetime(item.get("created_at"))
            if not is_fresh(posted, freshness_hours):
                continue

            title = item.get("title", "") or ""
            desc = item.get("description", "") or ""
            hay = f"{title} {desc}".lower()
            if terms and not any(t in hay for t in terms):
                continue

            location = item.get("location", "Germany") or "Germany"
            if locations and not any(loc.lower().replace(" remote", "") in location.lower() or loc.lower() in "europe remote" for loc in locations):
                # Arbeitnow is mainly Germany; keep Germany even when selected location says Germany.
                if "germany" not in [x.lower() for x in locations]:
                    continue

            jid = hashlib.sha256((title + item.get("company_name", "") + item.get("url", "")).encode()).hexdigest()[:16]
            out.append(JobPosting(
                id=jid,
                title=title,
                company=item.get("company_name", ""),
                location=location,
                country="Germany",
                url=item.get("url", ""),
                source=self.name,
                description=desc,
                posted_at=posted,
                remote=bool(item.get("remote")),
            ))
            if len(out) >= max_results:
                break
        return out
