"""C05/C07. One coordinator per app. Never await a provider inside a store transaction."""

import asyncio
import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, TypeAdapter

from app.contracts.types import (
    AppError, ErrorCode, ListingId, OperationId, Principal, ProfileId, ProfileVersion, ScanId,
    UserStatus, VersionId,
)
from app.delivery.service import MAX_RESULT_BYTES, DeliveryItem, DeliveryService, ScanResult, ScanStatus
from app.discovery.manual import SearchOptions, sample_support
from app.discovery.sources import MAX_RESULTS, SEARCH_URLS, Posting, Source, SourceClient
from app.foundation.audit import AuditEvent
from app.foundation.storage import Store
from app.model_gateway.client import MAX_CONCURRENT_REQUESTS, ModelGateway
from app.model_gateway.validation import Listing, Searches, ToolIntent, identifier, require
from app.shortlist.decisions import Observation, merge_observations, read_status
from app.shortlist.explanations import Support, explain, validated_listing
from app.shortlist.ranking import Freshness, classify_posting, posting_time, rank_key, utc

logger = logging.getLogger(__name__)
Trigger = Literal["startup", "manual", "scheduled"]
_POSTINGS = TypeAdapter(tuple[Posting, ...])


class SourceOutcome(BaseModel):
    model_config = ConfigDict(frozen=True)
    source: Source
    last_success: AwareDatetime | None
    error: ErrorCode | None = None
    stale: bool = False
    rejected_count: int = 0


class Card(BaseModel):
    model_config = ConfigDict(frozen=True)
    listing_id: ListingId
    posting: Posting
    stale: bool
    freshness: Freshness
    support: Support
    status: UserStatus | None = None
    revision: int = 0

    @property
    def recommended(self) -> bool:
        return self.support.status == "supported" and self.status is None


class ScanReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: ScanId
    profile_id: ProfileId
    profile_version: VersionId
    status: ScanStatus
    finished_at: AwareDatetime
    sources: tuple[SourceOutcome, ...]
    cards: tuple[Card, ...]
    current_profile: bool = True

    @property
    def shortlist(self) -> tuple[Card, ...]:
        return tuple(c for c in self.cards if c.recommended) if self.current_profile else ()


@dataclass(frozen=True)
class Receipt:
    run_id: ScanId
    profile_version: VersionId
    state: str
    joined: bool = field(default=False, compare=False)


@dataclass(frozen=True)
class Batch:
    source: Source
    postings: tuple[Posting, ...] = ()
    error: ErrorCode | None = None
    rejected_count: int = 0


class ScanCoordinator:
    def __init__(
        self, store: Store, delivery: DeliveryService, gateway: ModelGateway, *,
        client: SourceClient | None = None, enabled: frozenset[str] = frozenset(),
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        require(isinstance(enabled, frozenset) and enabled <= SEARCH_URLS.keys())
        require(not enabled or client is not None)
        self.store = store
        self.delivery = delivery
        self.gateway = gateway
        self.client = client
        self.enabled = enabled
        self.clock = clock
        self._tasks: dict[ScanId, asyncio.Task] = {}
        self._deliveries: set[asyncio.Task] = set()
        self._closed = False

    def request_scan(
        self, principal: Principal, profile_id: ProfileId, *, trigger: Trigger = "manual",
        inputs: tuple[Posting, ...] = (), options: SearchOptions | None = None,
    ) -> Receipt:
        """Call on the app event loop. A supplied batch is local-only, never a live search."""
        if self._closed:
            raise AppError(ErrorCode.UNAVAILABLE)
        loop = asyncio.get_running_loop()
        identifier(principal.id)
        identifier(profile_id)
        require(trigger in ("startup", "manual", "scheduled"))
        require(isinstance(inputs, tuple) and len(inputs) <= MAX_RESULTS)
        require(all(isinstance(x, Posting) and x.source in ("paste", "fixture") for x in inputs))
        require(len({x.source for x in inputs}) <= 1 and (not inputs or trigger == "manual"))
        require(bool(inputs or self.enabled))
        if options is not None:
            require(trigger == "manual" and isinstance(options, SearchOptions))
            require(inputs[0].source == "fixture" if inputs else bool(options.keywords))
        profile = self.store.confirmed_profile(principal, profile_id)
        with self.store.profile_transaction(principal, profile_id) as (db, current):
            if current != profile.id:
                raise AppError(ErrorCode.CONFLICT)
            row = db.execute(
                "SELECT run_id, profile_version, state, profile_id, live FROM discovery_runs "
                "WHERE state IN ('pending','running')"
            ).fetchone()
            if row:
                active_id, version, state, owner, live = row
                if owner != profile_id:
                    raise AppError(ErrorCode.CONFLICT)
                worker = self._tasks.get(active_id)
                if worker is not None and not worker.done():
                    if options is not None or inputs or not live or version != current:
                        raise AppError(ErrorCode.CONFLICT)
                    return Receipt(ScanId(active_id), current, state, joined=True)
                # The single app coordinator lost its worker, e.g. storage was
                # unavailable during cleanup. Retire and replace the row atomically.
                self._record(principal, ScanId(active_id), "interrupted")
                self._mark_interrupted(db, profile_id, ScanId(active_id))
            run = ScanId(uuid4().hex)
            db.execute(
                "INSERT INTO discovery_runs(run_id,profile_id,profile_version,trigger_kind,state,started_at,live) "
                "VALUES (?,?,?,?,'pending',?,?)",
                (run, profile_id, profile.id, trigger, utc(self.clock()).isoformat(), not inputs),
            )
        task = loop.create_task(self._execute(principal, profile, run, inputs, options))
        self._tasks[run] = task
        task.add_done_callback(lambda _: self._tasks.pop(run, None))
        return Receipt(run, profile.id, "pending")

    def receipt(self, principal: Principal, profile_id: ProfileId, run: ScanId) -> Receipt:
        identifier(run)
        with self.store.profile_transaction(principal, profile_id) as (db, _):
            row = db.execute("SELECT profile_version,state FROM discovery_runs WHERE profile_id=? AND run_id=?",
                             (profile_id, run)).fetchone()
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND)
        return Receipt(run, VersionId(row[0]), row[1])

    async def wait(self, principal: Principal, profile_id: ProfileId, run: ScanId) -> ScanReport:
        self.receipt(principal, profile_id, run)
        task = self._tasks.get(run)
        if task:
            await asyncio.shield(task)
        result = self.report(principal, profile_id, run)
        if result is None:
            raise AppError(ErrorCode.UNAVAILABLE, OperationId(run))
        return result

    def report(self, principal: Principal, profile_id: ProfileId, run: ScanId | None = None) -> ScanReport | None:
        """Latest published result or a specific run. Reading never creates a user decision."""
        if run is not None:
            identifier(run)
        with self.store.profile_transaction(principal, profile_id) as (db, version):
            row = db.execute(
                "SELECT report FROM discovery_runs WHERE profile_id=? AND report IS NOT NULL "
                "AND (? IS NULL OR run_id=?) ORDER BY rowid DESC LIMIT 1", (profile_id, run, run),
            ).fetchone()
            if row is None:
                return None
            try:
                result = ScanReport.model_validate_json(row[0])
            except ValueError:
                raise AppError(ErrorCode.UNAVAILABLE) from None
            now = utc(self.clock())
            cards = []
            for card in result.cards:
                decision = read_status(db, profile_id, card.listing_id)
                cards.append(card.model_copy(update={
                    "freshness": classify_posting(posting_time(card.posting), now),
                    "status": decision.status if decision else None,
                    "revision": decision.revision if decision else 0,
                }))
            return result.model_copy(update={"cards": _ordered(cards, now),
                                             "current_profile": result.profile_version == version})

    def latest_state(self, principal: Principal, profile_id: ProfileId) -> str | None:
        """A pending or interrupted run may have no published report."""
        with self.store.profile_transaction(principal, profile_id) as (db, _):
            row = db.execute(
                "SELECT state FROM discovery_runs WHERE profile_id=? ORDER BY rowid DESC LIMIT 1", (profile_id,),
            ).fetchone()
        return row[0] if row else None

    def tracked(self, principal: Principal, profile_id: ProfileId) -> list[dict]:
        """Return the newest evidence for each decision, including jobs absent from the latest scan."""
        now = utc(self.clock())
        with self.store.profile_transaction(principal, profile_id) as (db, version):
            decisions = {row[0]: (UserStatus(row[1]), row[2]) for row in db.execute(
                "SELECT listing_id, status, revision FROM listing_decisions WHERE profile_id=?", (profile_id,),
            )}
            if not decisions:
                return []
            results = []
            for (raw,) in db.execute(
                "SELECT report FROM discovery_runs WHERE profile_id=? AND report IS NOT NULL ORDER BY rowid DESC",
                (profile_id,),
            ):
                try:
                    report = ScanReport.model_validate_json(raw)
                except ValueError:
                    raise AppError(ErrorCode.UNAVAILABLE) from None
                for card in report.cards:
                    decision = decisions.pop(card.listing_id, None)
                    if decision:
                        results.append({
                            "run_id": report.run_id, "profile_version": report.profile_version,
                            "current_profile": report.profile_version == version,
                            "card": card.model_copy(update={
                                "freshness": classify_posting(posting_time(card.posting), now),
                                "status": decision[0], "revision": decision[1],
                            }),
                        })
                if not decisions:
                    break
            return results

    def selected_listing(
        self, principal: Principal, profile_id: ProfileId, run: ScanId, listing_id: ListingId,
    ) -> Listing:
        """Resolve a server-held selection for B5. Never accept listing text from the browser."""
        identifier(run)
        identifier(listing_id)
        report = self.report(principal, profile_id, run)
        if report is None:
            raise AppError(ErrorCode.NOT_FOUND)
        if not report.current_profile:
            raise AppError(ErrorCode.CONFLICT)
        for card in report.cards:
            if card.listing_id == listing_id:
                return validated_listing(card.listing_id, card.posting)
        raise AppError(ErrorCode.NOT_FOUND)

    def last_success(self, principal: Principal, profile_id: ProfileId) -> datetime | None:
        with self.store.profile_transaction(principal, profile_id) as (db, _):
            row = db.execute(
                "SELECT MAX(finished_at) FROM discovery_runs WHERE profile_id=? AND state='succeeded' "
                "AND live=1", (profile_id,),
            ).fetchone()
            return datetime.fromisoformat(row[0]) if row[0] else None

    def recover_interrupted(self, principal: Principal, profile_id: ProfileId) -> None:
        """Invoke once before accepting triggers, after the old app process has exited."""
        if self._tasks or self._deliveries:
            raise AppError(ErrorCode.CONFLICT)
        self.delivery.recover_interrupted(principal, profile_id)
        with self.store.profile_transaction(principal, profile_id) as (db, _):
            rows = db.execute("SELECT run_id FROM discovery_runs WHERE profile_id=? "
                              "AND state IN ('pending','running')", (profile_id,)).fetchall()
        for (run,) in rows:
            self._interrupt(principal, profile_id, run)

    async def shutdown(self, principal: Principal, profile_id: ProfileId) -> None:
        """Stop new triggers and wait even for delivery threads still awaiting reservation."""
        self._closed = True
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.gather(*self._deliveries, return_exceptions=True)
        self.recover_interrupted(principal, profile_id)

    def _record(self, principal: Principal, run: ScanId, state: str) -> None:
        logger.warning("Scan did not complete normally", extra={"run_id": run, "scan_status": state})
        self.store.audit.append(AuditEvent(OperationId(f"{run}_{state}"), principal.id,
                                           "scan_" + state, run, state, level="warning"))

    def _interrupt(self, principal: Principal, profile_id: ProfileId, run: ScanId) -> None:
        try:
            self._record(principal, run, "interrupted")
        finally:
            with self.store.profile_transaction(principal, profile_id) as (db, _):
                self._mark_interrupted(db, profile_id, run)

    def _mark_interrupted(self, db: sqlite3.Connection, profile_id: ProfileId, run: ScanId) -> None:
        db.execute("UPDATE discovery_runs SET state='interrupted',finished_at=? "
                   "WHERE run_id=? AND profile_id=? AND state IN ('pending','running')",
                   (utc(self.clock()).isoformat(), run, profile_id))

    async def _search(self, source: Source, intents: tuple[ToolIntent, ...], location: str = "") -> Batch:
        rows = []
        rejected = 0
        error = None
        try:
            async with asyncio.timeout(60):
                for intent in intents:
                    page = (await self.client.search_page(intent, location=location) if location
                            else await self.client.search_page(intent))
                    rows.extend(page.postings)
                    rejected += page.rejected_count
                    if len(rows) >= MAX_RESULTS:
                        break
            if rejected:
                error = ErrorCode.VALIDATION
        except TimeoutError:
            error = ErrorCode.TIMEOUT
        except AppError as exc:
            error = exc.code
        return Batch(source, tuple(rows[:MAX_RESULTS]), error, rejected)

    async def _retrieve(self, profile: ProfileVersion, inputs: tuple[Posting, ...],
                        options: SearchOptions | None = None) -> list[Batch]:
        if inputs:
            rows = inputs if options is None else tuple(p for p in inputs if options.matches(p))
            return [Batch(inputs[0].source, rows)]
        try:
            intents = (tuple(ToolIntent(source=s, query=options.keywords) for s in sorted(self.enabled))
                       if options else await self.gateway.plan_tools(profile))
            # Recheck the complete request before dispatching any provider call.
            Searches(searches=list(intents)).resolve()
            require(any(i.source in self.enabled for i in intents))
        except (AppError, ValueError, TypeError) as error:
            code = error.code if isinstance(error, AppError) else ErrorCode.VALIDATION
            return [Batch(source, error=code) for source in sorted(self.enabled)]
        groups = {s: tuple(dict.fromkeys(i for i in intents if i.source == s)) for s in sorted(self.enabled)}
        return list(await asyncio.gather(*(self._search(s, batch, options.location if options else "")
                                           for s, batch in groups.items() if batch)))

    def _combine(self, principal: Principal, pid: ProfileId, batches: list[Batch], now: datetime):
        observations = []
        outcomes = []
        with self.store.profile_transaction(principal, pid) as (db, _):
            for batch in batches:
                stamp, postings = now, batch.postings
                stale = False
                if batch.error:
                    old = db.execute("SELECT succeeded_at, postings FROM discovery_cache "
                                     "WHERE profile_id=? AND source=?", (pid, batch.source)).fetchone()
                    stamp = datetime.fromisoformat(old[0]) if old else None
                    # Fresh rows from a partial response take precedence over cached data.
                    if not postings and old:
                        postings = _POSTINGS.validate_json(old[1])
                        stale = bool(postings)
                outcomes.append(SourceOutcome(source=batch.source, last_success=stamp,
                                               error=batch.error, stale=stale,
                                               rejected_count=batch.rejected_count))
                observations.extend(Observation(p, stale) for p in postings)
            merged, aliases = merge_observations(db, pid, observations)
        return tuple(outcomes), merged, aliases

    async def _evaluate(self, profile: ProfileVersion, merged: dict[ListingId, Observation]) -> dict[ListingId, Support]:
        async def evaluate(key: ListingId, item: Observation) -> Support:
            try:
                return await explain(self.gateway, profile, key, item.posting)
            except (AppError, TimeoutError, ValueError):
                return Support(status="unavailable")

        # Workers take an item only when ready. Avoid filling the shared model queue
        # with an entire scan while profile or bullet requests also need capacity.
        pending = iter(merged.items())

        support = {}

        async def worker() -> None:
            for key, item in pending:
                support[key] = await evaluate(key, item)

        workers = (worker() for _ in range(min(len(merged), MAX_CONCURRENT_REQUESTS)))
        await asyncio.gather(*workers)
        return support

    async def _execute(self, principal: Principal, profile: ProfileVersion, run: ScanId,
                       inputs: tuple[Posting, ...], options: SearchOptions | None = None) -> None:
        pid = profile.profile_id
        try:
            with self.store.profile_transaction(principal, pid) as (db, _):
                changed = db.execute("UPDATE discovery_runs SET state='running' "
                                     "WHERE run_id=? AND profile_id=? AND state='pending'",
                                     (run, pid)).rowcount
                if not changed:
                    return
            batches = await self._retrieve(profile, inputs, options)
            now = utc(self.clock())
            outcomes, merged, aliases = self._combine(principal, pid, batches, now)
            if options and inputs:
                support = {key: sample_support(profile, item.posting) for key, item in merged.items()}
            else:
                support = await self._evaluate(profile, merged)
            status = ScanStatus.SUCCEEDED
            if batches and all(b.error and not b.postings for b in batches):
                status = ScanStatus.FAILED
            elif any(b.error for b in batches) or any(s.status == "unavailable" for s in support.values()):
                status = ScanStatus.PARTIAL
            if status != ScanStatus.SUCCEEDED:
                self._record(principal, run, status.value)
            with self.store.profile_transaction(principal, pid) as (db, _):
                decisions = {key: read_status(db, pid, key) for key in merged}
            finished = utc(self.clock())
            cards = []
            for key, item in merged.items():
                decision = decisions[key]
                cards.append(Card(
                    listing_id=key, posting=item.posting, stale=item.stale, support=support[key],
                    freshness=classify_posting(posting_time(item.posting), finished),
                    status=decision.status if decision else None, revision=decision.revision if decision else 0,
                ))
            report = ScanReport(run_id=run, profile_id=pid, profile_version=profile.id,
                                status=status, finished_at=finished, sources=outcomes,
                                cards=_ordered(cards, finished))

            def publish(db: sqlite3.Connection, current: VersionId) -> None:
                changed = db.execute(
                    "UPDATE discovery_runs SET state=?,finished_at=?,report=? "
                    "WHERE run_id=? AND profile_id=? AND state='running'",
                    (status, finished.isoformat(), report.model_dump_json(), run, pid),
                ).rowcount
                if not changed:
                    raise AppError(ErrorCode.CONFLICT)
                db.executemany("INSERT OR IGNORE INTO discovery_keys VALUES (?,?,?)",
                               [(pid, alias, key) for alias, key in aliases.items()])
                for batch in batches:
                    if batch.error is None:
                        db.execute("INSERT OR REPLACE INTO discovery_cache VALUES (?,?,?,?)",
                                   (pid, batch.source, now.isoformat(), _POSTINGS.dump_json(batch.postings)))

            result = ScanResult(run, pid, profile.id, status, tuple(_delivery(c) for c in report.shortlist))
            if len(result.encoded_items()) > MAX_RESULT_BYTES:
                # Preserve the complete B4 report and every recommendation. Long
                # source URLs need not be repeated in the bounded B3 digest.
                result = replace(result, items=tuple(
                    replace(item, url=None, summary=item.summary + " · View source in app")
                    for item in result.items
                ))
            self.delivery.save_result(principal, result, on_insert=publish)
        except (Exception, asyncio.CancelledError):
            try:
                self._interrupt(principal, pid, run)
            except AppError:
                logger.error("Scan recovery required", extra={"run_id": run})
            return

        # No transaction or scan lock is held while B3 rechecks consent and contacts SMTP.
        if not self._closed and (not inputs or inputs[0].source != "fixture"):
            delivery = asyncio.create_task(self._deliver(principal, pid, run))
            self._deliveries.add(delivery)
            delivery.add_done_callback(self._deliveries.discard)
            await asyncio.shield(delivery)

    async def _deliver(self, principal: Principal, pid: ProfileId, run: ScanId) -> None:
        try:
            await asyncio.to_thread(self.delivery.deliver, principal, pid, run)
        except AppError:
            logger.error("Delivery unavailable", extra={"run_id": run})


def _ordered(cards: list[Card], now: datetime) -> tuple[Card, ...]:
    return tuple(sorted(cards, key=lambda c: rank_key(
        c.posting, len(c.support.citations), c.listing_id, now,
    )))


def _delivery(card: Card) -> DeliveryItem:
    job = card.posting
    label = "Adzuna snippet" if job.source == "adzuna" else job.source
    summary = f"{label} · {card.freshness} · {job.employer} · {job.location}"
    return DeliveryItem(card.listing_id, job.content_version, job.title, summary, job.url, card.stale)
