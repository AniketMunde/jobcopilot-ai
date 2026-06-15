from __future__ import annotations

import hashlib
import requests
from app.connectors.base import JobConnector
from app.models.schemas import JobPosting
from app.utils.datetime_utils import parse_datetime, is_fresh


class RemotiveConnector(JobConnector):
    name = "remotive"
    endpoint = "https://remotive.com/api/remote-jobs"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        try:
            resp = requests.get(self.endpoint, params={"search": query}, timeout=20)
            resp.raise_for_status()
            data = resp.json().get("jobs", [])
        except Exception:
            return []

        out: list[JobPosting] = []
        for item in data:
            posted = parse_datetime(item.get("publication_date"))
            if not is_fresh(posted, freshness_hours):
                continue

            loc = item.get("candidate_required_location", "Remote") or "Remote"
            eu_ok = any(x.lower() in loc.lower() for x in ["europe", "germany", "worldwide", "remote", "anywhere"])
            if not eu_ok:
                continue

            jid = hashlib.sha256((item.get("title", "") + item.get("company_name", "") + item.get("url", "")).encode()).hexdigest()[:16]
            out.append(JobPosting(
                id=jid,
                title=item.get("title", ""),
                company=item.get("company_name", ""),
                location=loc,
                country="Remote Europe",
                url=item.get("url", ""),
                source=self.name,
                description=item.get("description", ""),
                posted_at=posted,
                remote=True,
                salary=item.get("salary"),
            ))
            if len(out) >= max_results:
                break
        return out
