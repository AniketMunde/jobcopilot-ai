from __future__ import annotations

import hashlib
import requests
from app.connectors.base import JobConnector
from app.models.schemas import JobPosting
from app.utils.datetime_utils import parse_datetime, is_fresh
from app.utils.job_filters import matches_query, matches_location


class RemotiveConnector(JobConnector):
    name = "remotive"
    endpoint = "https://remotive.com/api/remote-jobs"

    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        try:
            resp = requests.get(self.endpoint, timeout=20)
            resp.raise_for_status()
            data = resp.json().get("jobs", [])
        except Exception:
            raise

        out: list[JobPosting] = []
        for item in data:
            posted = parse_datetime(item.get("publication_date"))
            if not is_fresh(posted, freshness_hours):
                continue

            loc = item.get("candidate_required_location", "Remote") or "Remote"
            if not matches_query(query, item.get("title", ""), item.get("description", "")) or not matches_location(locations, loc, "", True):
                continue
            jid = hashlib.sha256((item.get("title", "") + item.get("company_name", "") + item.get("url", "")).encode()).hexdigest()[:16]
            out.append(JobPosting(
                id=jid,
                title=item.get("title", ""),
                company=item.get("company_name", ""),
                location=loc,
                country="",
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
