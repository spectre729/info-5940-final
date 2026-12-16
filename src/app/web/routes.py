"""Authenticated API used by the local browser screens."""

from base64 import b64decode
from binascii import Error as InvalidBase64
from dataclasses import asdict
from datetime import UTC, datetime
import logging
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StringConstraints

from app.bullets.service import BulletService
from app.contracts.types import (
    AppError, ClaimId, ErrorCode, ListingId, OperationId, Principal, ProfileId, ScanId, UserStatus, VersionId,
)
from app.delivery.service import DeliveryService
from app.discovery.manual import SearchOptions, sample_jobs
from app.discovery.scan import ScanCoordinator
from app.discovery.scheduler import Scheduler
from app.discovery.sources import SourceClient, ingest_pasted, replay_fixture
from app.foundation.access import LocalSessions
from app.foundation.storage import Store
from app.model_gateway.client import ModelGateway
from app.profile.service import DraftId, InvalidImport, ProfileService, Review, Source
from app.shortlist.decisions import Decisions

SESSION = "__Host-u01-session"
CSRF = "__Host-u01-csrf"
COOKIE = {"secure": True, "samesite": "strict", "path": "/"}
logger = logging.getLogger(__name__)
Identifier = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Za-z0-9_-]{1,96}$")]
Revision = Annotated[StrictInt, Field(ge=0, lt=2**63 - 1)]
Preferences = Annotated[tuple[tuple[str, str], ...], Field(max_length=32)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bootstrap(Input):
    token: Annotated[str, Field(min_length=1, max_length=128)]


class ImportSource(Input):
    kind: Literal["pdf", "text", "paste"]
    content: Annotated[str, Field(min_length=1, max_length=6_990_508)]

    def source(self) -> Source:
        if self.kind == "paste":
            return Source(self.kind, self.content)
        try:
            return Source(self.kind, b64decode(self.content, validate=True))
        except (ValueError, InvalidBase64):
            raise InvalidImport() from None


class Import(Input):
    sources: Annotated[tuple[ImportSource, ...], Field(min_length=1, max_length=8)]
    preferences: Preferences = ()
    expected_version: Identifier | None = None


class ClaimReview(Input):
    claim_id: Identifier
    action: Literal["accept", "correct", "reject", "defer"]
    correction: Annotated[str, Field(max_length=4000)] | None = None


class Confirm(Input):
    draft_id: Identifier
    edits: Annotated[tuple[ClaimReview, ...], Field(max_length=250)]
    expected_version: Identifier | None
    operation_id: Identifier
    preferences: Preferences | None = None


class DeleteProfile(Input):
    expected_version: Identifier
    operation_id: Identifier


class ScanInput(Input):
    mode: Literal["live", "sample", "fixture", "paste"] = "live"
    search: SearchOptions | None = None
    text: Annotated[str, Field(min_length=1, max_length=30_000)] | None = None
    url: Annotated[str, Field(max_length=2048)] | None = None
    title: Annotated[str, Field(min_length=1, max_length=300)] | None = None


class StatusInput(Input):
    status: UserStatus
    expected_revision: Revision
    operation_id: Identifier


class BulletDecision(Input):
    accept: StrictBool


class DeliveryInput(Input):
    recipient: Annotated[str, Field(max_length=254)] | None
    enabled: StrictBool
    expected_revision: Revision
    operation_id: Identifier


class Backend:
    """Own the active profile and the one scan coordinator for this process."""

    def __init__(
        self, store: Store, gateway: ModelGateway, delivery: DeliveryService, principal: Principal, *,
        sources: SourceClient | None = None, enabled: frozenset[str] = frozenset(), fixture: bytes | None = None,
        model_mode: Literal["live", "synthetic", "disabled", "unknown"] = "unknown",
    ):
        self.store = store
        self.gateway = gateway
        self.delivery = delivery
        self.principal = principal
        self.sources = sources
        self.enabled = enabled
        self.fixture = fixture
        self.model_mode = model_mode
        self.sessions = LocalSessions(principal)
        self.profiles = ProfileService(store, gateway)
        self.bullets = BulletService(store, gateway)
        self.decisions = Decisions(store)
        self.scans = self._coordinator()
        self.scheduler: Scheduler | None = None
        self.active: ProfileId | None = None
        self.deleting = False

    def _coordinator(self) -> ScanCoordinator:
        return ScanCoordinator(self.store, self.delivery, self.gateway, client=self.sources, enabled=self.enabled)

    def start(self) -> None:
        self.active = self.store.active_profile_id(self.principal)
        self.start_scheduler()

    def start_scheduler(self) -> None:
        if self.scheduler is None and self.active is not None:
            scheduler = Scheduler(self.scans, self.principal, self.active)
            scheduler.start()
            self.scheduler = scheduler

    async def stop(self) -> None:
        await self.stop_scheduler()

    async def stop_scheduler(self) -> None:
        if self.scheduler is not None:
            scheduler = self.scheduler
            self.scheduler = None
            await scheduler.stop()

    def current(self) -> ProfileId:
        if self.deleting:
            raise AppError(ErrorCode.CONFLICT)
        if self.active is None:
            raise AppError(ErrorCode.NOT_FOUND)
        return self.active

    async def delete(self, principal: Principal, data: DeleteProfile) -> None:
        profile_id = self.current()
        if self.store.confirmed_profile(principal, profile_id).id != data.expected_version:
            raise AppError(ErrorCode.CONFLICT)
        self.deleting = True
        try:
            await self.stop_scheduler()
            self.profiles.delete_profile(
                principal, profile_id, expected_version=VersionId(data.expected_version),
                operation_id=OperationId(data.operation_id),
            )
            self.active = None
        finally:
            self.scans = self._coordinator()
            self.deleting = False
            try:
                self.start_scheduler()
            except AppError as error:
                logger.warning("Scan scheduler could not restart", extra={"error_code": error.code.value})


def router(backend: Backend) -> APIRouter:
    api = APIRouter(prefix="/api")

    def auth(request: Request) -> Principal:
        return backend.sessions.authenticate(
            request.cookies.get(SESSION, ""),
            write=request.method not in ("GET", "HEAD"),
            csrf=request.headers.get("x-csrf-token"),
        )

    Owner = Annotated[Principal, Depends(auth)]

    @api.post("/session", status_code=204)
    def start_session(data: Bootstrap, response: Response):
        tokens = backend.sessions.exchange(data.token)
        response.set_cookie(SESSION, tokens.session, httponly=True, max_age=3600, **COOKIE)
        response.set_cookie(CSRF, tokens.csrf, max_age=3600, **COOKIE)

    @api.get("/session")
    def session(_: Owner):
        return {"authenticated": True}

    @api.delete("/session", status_code=204)
    def end_session(request: Request, response: Response, _: Owner):
        backend.sessions.revoke(request.cookies[SESSION], csrf=request.headers["x-csrf-token"])
        response.delete_cookie(SESSION, httponly=True, **COOKIE)
        response.delete_cookie(CSRF, **COOKIE)

    # The isolated review shares session handling, but registers no regular
    # scan, scheduler, profile mutation, model or delivery capabilities.
    if hasattr(backend, "review_routes"):
        backend.review_routes(api, Owner)
        return api

    @api.get("/profile")
    def profile(owner: Owner):
        current = None if backend.active is None else backend.profiles.confirmed_profile(owner, backend.current())
        return {"profile": current}

    @api.post("/profile/imports", status_code=201)
    async def import_profile(data: Import, owner: Owner):
        if backend.deleting:
            raise AppError(ErrorCode.CONFLICT)
        profile_id = backend.active or ProfileId(uuid4().hex)
        version = VersionId(data.expected_version) if data.expected_version is not None else None
        draft = await backend.profiles.propose_profile(
            owner, profile_id, tuple(source.source() for source in data.sources),
            preferences=data.preferences, expected_version=version,
        )
        return {**asdict(draft), "conflicts": draft.conflicts}

    @api.post("/profile/edits", status_code=201)
    def edit_profile(owner: Owner):
        draft = backend.profiles.edit_profile(owner, backend.current())
        return {**asdict(draft), "conflicts": draft.conflicts}

    @api.post("/profile/confirm")
    async def confirm_profile(data: Confirm, owner: Owner):
        if backend.deleting or (backend.active is None) != (data.expected_version is None):
            raise AppError(ErrorCode.CONFLICT)
        version = VersionId(data.expected_version) if data.expected_version is not None else None
        if version is not None and backend.profiles.confirmed_profile(owner, backend.current()).id != version:
            raise AppError(ErrorCode.CONFLICT)
        profile = backend.profiles.confirm_profile(
            owner, DraftId(data.draft_id),
            tuple(Review(ClaimId(edit.claim_id), edit.action, edit.correction) for edit in data.edits),
            expected_version=version, operation_id=OperationId(data.operation_id), preferences=data.preferences,
        )
        backend.active = profile.profile_id
        backend.start_scheduler()
        return profile

    @api.delete("/profile/drafts/{draft_id}", status_code=204)
    def abandon(draft_id: Identifier, owner: Owner):
        backend.profiles.abandon(owner, DraftId(draft_id))

    @api.delete("/profile", status_code=204)
    async def delete_profile(data: DeleteProfile, owner: Owner):
        await backend.delete(owner, data)

    @api.post("/scans", status_code=202)
    async def scan(owner: Owner, response: Response, data: ScanInput = ScanInput()):
        now = datetime.now(UTC)
        if data.mode != "paste" and any(value is not None for value in (data.text, data.title, data.url)):
            raise AppError(ErrorCode.VALIDATION)
        if data.search and data.mode not in ("live", "sample"):
            raise AppError(ErrorCode.VALIDATION)
        options = data.search
        if data.mode == "sample":
            inputs = sample_jobs(now)
            options = options or SearchOptions()
        elif data.mode == "paste":
            if data.text is None:
                raise AppError(ErrorCode.VALIDATION)
            inputs = (ingest_pasted(data.text, url=data.url, title=data.title or "Pasted job", now=now),)
        elif data.mode == "fixture":
            if backend.fixture is None:
                raise AppError(ErrorCode.UNAVAILABLE)
            inputs = replay_fixture(backend.fixture, now=now)
        else:
            inputs = ()
        receipt = backend.scans.request_scan(owner, backend.current(), inputs=inputs, options=options)
        if receipt.joined:
            response.status_code = 200
        response.headers["Location"] = f"/api/scans/{receipt.run_id}"
        return receipt

    def scan_view(owner: Principal, run: ScanId | None = None):
        if backend.active is None and run is None:
            return {"receipt": None, "report": None, "shortlist": []}
        profile_id = backend.current()
        receipt = backend.scans.receipt(owner, profile_id, run) if run is not None else None
        report = backend.scans.report(owner, profile_id, run)
        return {"receipt": receipt, "report": report, "shortlist": report.shortlist if report else ()}

    @api.get("/shortlist")
    def shortlist(owner: Owner):
        return scan_view(owner)

    @api.get("/tracked")
    def tracked(owner: Owner):
        return backend.scans.tracked(owner, backend.current())

    @api.get("/scans/{run_id}")
    def scan_status(run_id: Identifier, owner: Owner):
        return scan_view(owner, ScanId(run_id))

    @api.get("/scans/{run_id}/listings/{listing_id}")
    def listing_detail(run_id: Identifier, listing_id: Identifier, owner: Owner):
        return backend.scans.selected_listing(owner, backend.current(), ScanId(run_id), ListingId(listing_id))

    @api.put("/listings/{listing_id}/status")
    def listing_status(listing_id: Identifier, data: StatusInput, owner: Owner):
        return backend.decisions.set_status(
            owner, backend.current(), ListingId(listing_id), data.status,
            expected_revision=data.expected_revision, operation_id=OperationId(data.operation_id),
        )

    @api.post("/scans/{run_id}/listings/{listing_id}/bullet-preview", status_code=201)
    async def bullet_preview(run_id: Identifier, listing_id: Identifier, owner: Owner, data: Input | None = None):
        profile_id = backend.current()
        listing = backend.scans.selected_listing(owner, profile_id, ScanId(run_id), ListingId(listing_id))
        return await backend.bullets.propose(owner, profile_id, listing)

    @api.get("/listings/{listing_id}/bullet-arrangement")
    def saved_bullets(listing_id: Identifier, owner: Owner):
        return {"arrangement": backend.bullets.saved(owner, backend.current(), ListingId(listing_id))}

    @api.post("/bullet-previews/{proposal_id}/decision", status_code=204)
    def decide_bullets(proposal_id: Identifier, data: BulletDecision, owner: Owner):
        backend.current()
        backend.bullets.decide(owner, proposal_id, accept=data.accept)

    @api.get("/delivery")
    def delivery_settings(owner: Owner):
        return {
            "settings": backend.delivery.settings(owner, backend.current()),
            "relay_configured": backend.delivery.relay_configured,
        }

    @api.put("/delivery")
    def configure_delivery(data: DeliveryInput, owner: Owner):
        return backend.delivery.configure_delivery(
            owner, backend.current(), recipient=data.recipient, enabled=data.enabled,
            expected_revision=data.expected_revision, operation_id=OperationId(data.operation_id),
        )

    @api.get("/scans/{run_id}/delivery")
    def delivery_attempt(run_id: Identifier, owner: Owner):
        return backend.delivery.attempt(owner, backend.current(), ScanId(run_id))

    @api.get("/health")
    def health(owner: Owner):
        scheduler = backend.scheduler
        last_success = backend.scans.last_success(owner, backend.current()) if backend.active is not None else None
        return {
            "profile_configured": backend.active is not None,
            "sources": sorted(backend.enabled),
            "fixture_available": backend.fixture is not None,
            "model_mode": backend.model_mode,
            "latest_scan_state": backend.scans.latest_state(owner, backend.current()) if backend.active else None,
            "relay_configured": backend.delivery.relay_configured,
            "scheduler_error": scheduler.last_error if scheduler is not None else None,
            "automatic_scans": getattr(backend, "automatic_scans", True),
            "last_successful_live_scan": last_success,
            **getattr(backend, "recovery_health", {}),
        }

    return api
