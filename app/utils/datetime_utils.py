from __future__ import annotations

from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return ensure_aware_utc(value)
    if isinstance(value, (int, float)):
        # Some APIs use Unix seconds, some use milliseconds.
        if value > 10_000_000_000:
            value = value / 1000
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
    text = str(value).strip()
    if not text:
        return None
    # ISO timestamps: 2026-06-14T10:30:00Z or 2026-06-14T10:30:00
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return ensure_aware_utc(dt)
    except Exception:
        pass
    # RFC 2822 timestamps from RSS/Google-like feeds.
    try:
        return ensure_aware_utc(parsedate_to_datetime(text))
    except Exception:
        return None


def is_fresh(posted_at: datetime | None, freshness_hours: int) -> bool:
    if posted_at is None:
        return False
    cutoff = utc_now() - timedelta(hours=int(freshness_hours))
    return cutoff <= ensure_aware_utc(posted_at) <= utc_now()
