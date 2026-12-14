"""Deterministic B4 ordering and date precision rules."""

import re
from datetime import UTC, datetime, timedelta
from typing import Literal

from app.discovery.sources import Posting
from app.model_gateway.validation import require

Freshness = Literal["fresh", "older", "unknown"]
WINDOW = timedelta(hours=72)
_EXACT = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:[0-5]\d)")


def utc(value: datetime) -> datetime:
    require(isinstance(value, datetime) and value.utcoffset() is not None)
    return value.astimezone(UTC)


def posting_time(item: Posting) -> datetime | None:
    if (item.conflicting_time or not item.posted or item.posted.endswith("-00:00")
            or not _EXACT.fullmatch(item.posted)):
        return None
    try:
        stamp = utc(datetime.fromisoformat(item.posted))
        # A future timestamp at retrieval cannot become trustworthy simply by waiting.
        return stamp if stamp <= utc(item.fetched_at) else None
    except (ValueError, OverflowError):
        return None


def classify_posting(posted_at: datetime | None, now: datetime) -> Freshness:
    now = utc(now)
    if posted_at is None or posted_at.utcoffset() is None:
        return "unknown"
    age = now - utc(posted_at)
    if age < timedelta(0):
        return "unknown"
    return "fresh" if age <= WINDOW else "older"


def rank_key(posting: Posting, fit: int, listing_id: str, now: datetime) -> tuple:
    stamp = posting_time(posting)
    freshness = classify_posting(stamp, now)
    # At equal freshness and fit, prefer the newest exact posting, then stable ID.
    age = utc(now) - stamp if freshness != "unknown" else timedelta.max
    return ({"fresh": 0, "older": 1, "unknown": 2}[freshness], -fit, age, listing_id)
