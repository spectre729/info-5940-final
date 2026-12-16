"""Fetch one public employer board. Search filters are applied only locally."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx

from app.contracts.types import AppError, ErrorCode
from app.discovery.manual import SearchOptions
from app.discovery.sources import MAX_RESULTS, SOURCE_TIMEOUT, Posting, SearchPage
from app.model_gateway.validation import bounded, require

MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_BOARD_ROWS = 1000
SLUG = re.compile(r"[A-Za-z0-9_-]{1,80}")
WORK = {"Remote": "remote", "Hybrid": "hybrid", "OnSite": "onsite"}


async def fetch_board(board, transport, options):
    try:
        async with httpx.AsyncClient(transport=transport, trust_env=False, follow_redirects=False,
                                     timeout=SOURCE_TIMEOUT) as client:
            async with client.stream("GET", board.endpoint, headers={"Accept": "application/json"}) as response:
                if response.status_code != 200:
                    code = ErrorCode.RATE_LIMITED if response.status_code == 429 else ErrorCode.UNAVAILABLE
                    raise AppError(code)
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    require(len(body) + len(chunk) <= MAX_RESPONSE_BYTES)
                    body.extend(chunk)
                return board.decode(bytes(body), options, datetime.now(UTC))
    except httpx.TimeoutException:
        raise AppError(ErrorCode.TIMEOUT) from None
    except httpx.HTTPError:
        raise AppError(ErrorCode.UNAVAILABLE) from None


@dataclass(frozen=True, slots=True)
class AshbyBoard:
    slug: str
    company: str

    def __post_init__(self):
        require(bool(SLUG.fullmatch(self.slug)))
        bounded(self.company, 300)

    @property
    def endpoint(self):
        return f"https://api.ashbyhq.com/posting-api/job-board/{self.slug}"

    def decode(self, body: bytes, options: SearchOptions, now: datetime) -> SearchPage:
        try:
            data = json.loads(body)
            rows = data["jobs"]
            require(data["apiVersion"] == "1" and isinstance(rows, list) and len(rows) <= MAX_BOARD_ROWS)
        except (TypeError, ValueError, KeyError, RecursionError):
            raise AppError(ErrorCode.VALIDATION) from None
        postings = {}
        rejected = 0
        for row in rows:
            try:
                require(isinstance(row, dict) and type(row.get("isListed")) is bool)
                if not row["isListed"]:
                    continue
                url = urlsplit(row["jobUrl"])
                path = url.path.strip("/").split("/")
                require(url.scheme == "https" and url.netloc.casefold() == "jobs.ashbyhq.com"
                        and len(path) == 2 and path[0].casefold() == self.slug.casefold()
                        and all(SLUG.fullmatch(part) for part in path))
                # Rebuild the destination from validated components. Tracking and fragments are discarded.
                canonical = f"https://jobs.ashbyhq.com/{self.slug}/{path[1]}"
                posting = Posting(
                    source="ashby", source_id=f"{self.slug.casefold()}/{path[1]}",
                    title=row["title"], employer=self.company, location=row.get("location") or "",
                    text=row["descriptionPlain"], url=canonical, fetched_at=now,
                    posted=row.get("publishedAt"), work_arrangement=WORK.get(row.get("workplaceType"), "unknown"),
                )
                if (all(word in posting.title.casefold() for word in options.keywords.casefold().split())
                        and options.location.casefold() in posting.location.casefold()):
                    postings.setdefault(canonical, posting)
            except (AppError, AttributeError, KeyError, TypeError, ValueError):
                rejected += 1
        return SearchPage(tuple(postings.values())[:MAX_RESULTS], rejected)

    async def search_page(self, transport: httpx.AsyncBaseTransport, options: SearchOptions) -> SearchPage:
        return await fetch_board(self, transport, options)
