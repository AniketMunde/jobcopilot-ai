from __future__ import annotations

from app.connectors.adzuna import AdzunaConnector
from app.connectors.arbeitnow import ArbeitnowConnector
from app.connectors.google_cse import GoogleCSEConnector
from app.connectors.jooble import JoobleConnector
from app.connectors.remotive import RemotiveConnector
from app.connectors.berlin_startup_jobs import BerlinStartupJobsConnector
from app.connectors.sample import SampleConnector
from app.connectors.base import JobConnector
from app.core.config import get_settings


def get_connectors(include_sample: bool | None = None) -> list[JobConnector]:
    settings = get_settings()
    connectors: list[JobConnector] = [
        AdzunaConnector(),       # real API if keys exist
        JoobleConnector(),       # real API if key exists
        GoogleCSEConnector(),    # real Google web results if keys exist
        ArbeitnowConnector(),    # public Germany source, no key
        RemotiveConnector(),     # public remote source, no key
        BerlinStartupJobsConnector(),  # public Berlin/startup source, no key
    ]
    if include_sample is None:
        include_sample = settings.enable_sample_jobs
    if include_sample:
        connectors.append(SampleConnector())
    return connectors
