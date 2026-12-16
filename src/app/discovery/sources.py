"""C04. Only configured searches can open a connection. Attribution URLs are data."""

import asyncio
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, Self
from urllib.parse import parse_qsl, unquote, unquote_plus, urlencode, urlsplit, urlunsplit

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.contracts.types import AppError, ErrorCode, ListingId
from app.foundation.access import CredentialPurpose
from app.model_gateway.client import TRANSIENT, _delay
from app.model_gateway.validation import Searches, ToolIntent, bounded, require

Source = Literal["adzuna", "usajobs", "ashby", "greenhouse", "paste", "fixture"]
SEARCH_URLS = {
    "adzuna": "https://api.adzuna.com/v1/api/jobs/us/search/1",
    "usajobs": "https://data.usajobs.gov/api/search",
}
SOURCE_TIMEOUT = 15
MAX_RESULTS = 25


def digest(*parts: str) -> str:
    return sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def _canonical_url(value: str) -> str:
    parts = urlsplit(value)
    require(parts.scheme in ("http", "https") and bool(parts.hostname) and parts.username is None)
    require(not re.search(r"[\s\\\x00-\x1f]", value) and parts.port != 0)
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_"))
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"), urlencode(query), ""))


class Posting(BaseModel):
    """Immutable received evidence. The original time string may have insufficient precision."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    source: Source
    source_id: str | None = None
    title: str
    employer: str = ""
    location: str = ""
    text: str
    url: str | None = None
    fetched_at: AwareDatetime
    posted: str | None = None
    deadline: str | None = None
    conflicting_time: bool = False
    work_arrangement: Literal["remote", "onsite", "hybrid", "unknown"] = "unknown"
    eligibility: Literal["unknown", "ineligible"] = "unknown"

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        bounded(self.title, 300)
        bounded(self.text, 60_000)
        if self.source == "paste":
            require(not re.fullmatch(r"(?:[a-z][\w+.-]*://|www\.)\S+", self.text.strip(), re.I))
        for item in (self.employer, self.location):
            if item:
                bounded(item, 300)
        for item in (self.posted, self.deadline, self.source_id):
            if item is not None:
                bounded(item, 200)
        if self.url is not None:
            _canonical_url(bounded(self.url, 60_000 if self.source == "adzuna" else 2048))
        return self

    @property
    def listing_id(self) -> ListingId:
        if self.source_id:
            return ListingId(digest(self.source, self.source_id.strip()))
        return self.fallback_id

    @property
    def fallback_id(self) -> ListingId:
        url = _canonical_url(self.url) if self.url else ""
        # Keep demo records isolated. Different unattributed pastes can share a generic title.
        scope = "fixture" if self.source == "fixture" else "fallback"
        key = (normalized(self.employer), normalized(self.title), normalized(self.location), url)
        return ListingId(digest(scope, *key, "" if url or self.employer else normalized(self.text)))

    @property
    def content_version(self) -> str:
        return digest(normalized(self.title), normalized(self.text),
                      normalized(self.employer), normalized(self.location),
                      _canonical_url(self.url) if self.url else "", self.posted or "", self.deadline or "",
                      self.work_arrangement, self.eligibility)

    @property
    def evidence_link(self) -> str:
        return self.url or f"evidence:{self.listing_id}"


def ingest_pasted(text: str, *, now: datetime, url: str | None = None,
                  title: str = "Pasted job", employer: str = "", location: str = "") -> Posting:
    try:
        return Posting(source="paste", text=text, fetched_at=now, url=url, title=title,
                       employer=employer, location=location)
    except ValueError:
        raise AppError(ErrorCode.VALIDATION) from None


def replay_fixture(data: bytes, *, now: datetime) -> tuple[Posting, ...]:
    """The caller selects an approved local fixture. No paths or URLs are opened here."""
    require(isinstance(data, bytes) and len(data) <= 1_048_576)
    try:
        rows = json.loads(data)
        require(isinstance(rows, list) and 0 < len(rows) <= MAX_RESULTS)
        return tuple(Posting(source="fixture", fetched_at=now, **row) for row in rows)
    except (TypeError, ValueError, RecursionError):
        raise AppError(ErrorCode.VALIDATION) from None


class ReviewCounts(BaseModel):
    """Only aggregate counts may accompany an academic review page."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    returned: int = Field(ge=0, le=MAX_RESULTS)
    usable: int = Field(ge=0, le=MAX_RESULTS)
    malformed: int = Field(ge=0, le=MAX_RESULTS)
    protected: int = Field(ge=0, le=MAX_RESULTS)
    overflow: int = Field(ge=0, le=MAX_RESULTS)
    withheld: int = Field(ge=0, le=MAX_RESULTS)


@dataclass(frozen=True)
class SearchPage:
    postings: tuple[Posting, ...]
    rejected_count: int
    review: ReviewCounts | None = None


def _posting(source: str, row: dict, now: datetime) -> Posting:
    require(isinstance(row, dict))
    if source == "adzuna":
        row = _adzuna_fields(row)
        return Posting(
            source="adzuna", source_id=row.get("id"), title=row["title"],
            employer=row.get("company", {}).get("display_name", ""),
            location=row.get("location", {}).get("display_name", ""),
            text=row["description"], url=row.get("redirect_url"), fetched_at=now, posted=row.get("created"),
        )
    detail = row["MatchedObjectDescriptor"]
    require(isinstance(detail, dict))
    return Posting(
        source="usajobs", source_id=row.get("MatchedObjectId") or detail.get("PositionID"),
        title=detail["PositionTitle"], employer=detail.get("OrganizationName", ""),
        location=detail.get("PositionLocationDisplay", ""), url=detail["PositionURI"],
        text=detail["QualificationSummary"], fetched_at=now,
        posted=detail.get("PublicationStartDate"), deadline=detail.get("ApplicationCloseDate"),
    )


def _adzuna_fields(row: dict) -> dict:
    clean = row.copy()
    identifier = row.get("id")
    if type(identifier) is int:
        require(identifier >= 0)
        clean["id"] = str(identifier)
    for field in ("company", "location"):
        obj = row.get(field)
        require(obj is None or isinstance(obj, dict))
        if obj is None or obj.get("display_name") is None:
            clean[field] = {}
    return clean


def contains_secret(value: str, secrets: tuple[str, ...]) -> bool:
    """Inspect decoded copies only. Public app_id and attribution are not keys."""
    for decode in (unquote, unquote_plus):
        raw = value
        for _ in range(6):
            if any(secret and secret in raw for secret in secrets):
                return True
            if re.search(r"[?&#](?:app_key|api_key|authorization-key|access_token)=[^&#]+", raw, re.I):
                return True
            decoded = decode(raw)
            if decoded == raw:
                break
            raw = decoded
        else:
            # Fail closed on excessively nested encodings.
            return True
    return False


def _review_link(posting: Posting, url, safe) -> Posting:
    # Never repair or partially strip an opaque destination. Only attach a
    # separately validated link, before any identity or content hash is made.
    if not isinstance(url, str):
        return posting
    try:
        # Posting already requires an absolute HTTP(S) URL without userinfo.
        linked = Posting(**{**posting.model_dump(), "url": url})
        return linked if safe(linked) else posting
    except (AppError, ValueError, UnicodeError):
        return posting


def _review_page(rows, now, safe, page_size):
    items = []
    protected = malformed = withheld = 0
    for row in rows[:page_size]:
        try:
            require(isinstance(row, dict))
            evidence = _posting("adzuna", dict(row, redirect_url=None), now)
            if not safe(evidence):
                protected += 1
                continue
            posting = _review_link(evidence, row.get("redirect_url"), safe)
            require(posting.source_id or posting.url)
            if not posting.url:
                withheld += 1
            items.append(posting)
        except AppError as error:
            if error.code != ErrorCode.VALIDATION:
                raise
            malformed += 1
        except (KeyError, TypeError, ValueError):
            malformed += 1
    counts = ReviewCounts(returned=len(rows), usable=len(items), malformed=malformed,
                          protected=protected, overflow=max(0, len(rows) - page_size), withheld=withheld)
    return SearchPage(tuple(items), len(rows) - len(items), counts)


def _decode(source: str, body: bytes, now: datetime, *, review_safe=None, adzuna_key: str = "",
            review_page_size=3) -> SearchPage:
    data = json.loads(body)
    rows = data["results"] if source == "adzuna" else data["SearchResult"]["SearchResultItems"]
    require(isinstance(rows, list) and len(rows) <= MAX_RESULTS)
    if review_safe is not None and source == "adzuna":
        return _review_page(rows, now, review_safe, review_page_size)
    items = []
    protected = malformed = 0
    for row in rows if review_safe is None else rows[:3]:
        try:
            posting = _posting(source, row, now)
            if review_safe is not None and not review_safe(posting):
                protected += 1
                continue
            if source == "adzuna" and posting.url and contains_secret(posting.url, (adzuna_key,)):
                posting = posting.model_copy(update={"url": None})
            items.append(posting)
        except AppError as error:
            if error.code != ErrorCode.VALIDATION:
                raise
            malformed += 1
        except (KeyError, AttributeError, TypeError, ValueError):
            # Keep only the count. A malformed row or validation message may contain private data.
            malformed += 1
    counts = None
    if review_safe is not None:
        counts = ReviewCounts(returned=len(rows), usable=len(items), malformed=malformed,
                              protected=protected, overflow=max(0, len(rows) - 3), withheld=0)
    return SearchPage(tuple(items), len(rows) - len(items), counts)


class SourceClient:
    """One request plus at most one transient retry within a shared 15-second deadline."""

    def __init__(self, credential: Callable[[CredentialPurpose], bytes], *,
                 transport: httpx.AsyncBaseTransport | None = None,
                 retry: bool = True, page_size: int = MAX_RESULTS,
                 review_safe: Callable[[Posting], bool] | None = None,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.credential = credential
        require(1 <= page_size <= MAX_RESULTS)
        self.page_size = page_size
        self.review_safe = review_safe
        self.retry = retry
        self.transport = transport
        self.clock = clock

    def _request(self, intent: ToolIntent, location: str = "") -> httpx.Request:
        def secret(purpose: CredentialPurpose) -> str:
            value = self.credential(purpose).decode("ascii")
            if not re.fullmatch(r"[!-~]{1,512}", value):
                raise AppError(ErrorCode.UNAVAILABLE)
            return value

        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if intent.source == "adzuna":
            params = {"what": intent.query, "results_per_page": self.page_size,
                      "app_id": secret(CredentialPurpose.ADZUNA_APP_ID),
                      "app_key": secret(CredentialPurpose.ADZUNA_APP_KEY)}
        else:
            params = {"Keyword": intent.query, "ResultsPerPage": self.page_size}
            if self.page_size < MAX_RESULTS:
                params["Fields"] = "Full"
            headers.update({"User-Agent": secret(CredentialPurpose.USAJOBS_USER_AGENT),
                            "Authorization-Key": secret(CredentialPurpose.USAJOBS_KEY)})
        if location:
            require(len(location) <= 100 and bool(re.fullmatch(r"[\w .,'-]+", location)))
            params["where" if intent.source == "adzuna" else "LocationName"] = location
        return httpx.Request("GET", SEARCH_URLS[intent.source], params=params, headers=headers,
                             extensions={"timeout": httpx.Timeout(SOURCE_TIMEOUT).as_dict()})

    async def search(self, intent: ToolIntent) -> tuple[Posting, ...]:
        """Return usable postings for callers that do not consume per-source diagnostics."""
        page = await self.search_page(intent)
        require(bool(page.postings) or not page.rejected_count)
        return page.postings

    async def search_page(self, intent: ToolIntent, *, location: str = "") -> SearchPage:
        require(isinstance(intent, ToolIntent))
        Searches(searches=[intent]).resolve()
        try:
            async with asyncio.timeout(SOURCE_TIMEOUT):
                request = await asyncio.to_thread(self._request, intent, location)
                if self.transport is not None:
                    return await self._fetch(self.transport, request, intent.source)
                # No redirect handling, ambient proxies or client-level logging of credential URLs.
                async with httpx.AsyncHTTPTransport(trust_env=False) as transport:
                    return await self._fetch(transport, request, intent.source)
        except (TimeoutError, httpx.TimeoutException):
            code = ErrorCode.TIMEOUT
        except AppError as error:
            code = error.code
        except Exception:
            code = ErrorCode.UNAVAILABLE
        raise AppError(code)

    async def _fetch(self, transport: httpx.AsyncBaseTransport, request: httpx.Request,
                     source: str) -> SearchPage:
        for attempt in range(2):
            delay = 1.0
            try:
                response = await transport.handle_async_request(request)
                try:
                    status = response.status_code
                    if status == 200:
                        require(response.headers.get("content-encoding", "identity") == "identity")
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            require(len(body) + len(chunk) <= 1_048_576)
                            body.extend(chunk)
                        return _decode(source, bytes(body), self.clock(), review_safe=self.review_safe,
                                       adzuna_key=request.url.params.get("app_key", "") if source == "adzuna" else "",
                                       review_page_size=self.page_size)
                    if status not in TRANSIENT:
                        raise AppError(ErrorCode.UNAVAILABLE)
                    code = {429: ErrorCode.RATE_LIMITED, 408: ErrorCode.TIMEOUT,
                            504: ErrorCode.TIMEOUT}.get(status, ErrorCode.UNAVAILABLE)
                    delay = _delay(response.headers.get("retry-after"))
                finally:
                    await response.aclose()
            except httpx.TimeoutException:
                code = ErrorCode.TIMEOUT
            except (httpx.ConnectError, httpx.ReadError):
                code = ErrorCode.UNAVAILABLE
            if not self.retry or attempt or delay is None or delay >= SOURCE_TIMEOUT:
                raise AppError(code)
            await asyncio.sleep(delay)
        raise AppError(ErrorCode.UNAVAILABLE)
