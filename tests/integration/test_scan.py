"""B4 service integration with synthetic provider, HTTP and mail boundaries."""

import asyncio
import json
import os
import sqlite3
import sys
import threading
from contextlib import closing
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from hypothesis import given, seed, settings, strategies as st

if sys.platform == "win32":
    # Only the event encoder is used. B1's Unix collector never runs in these tests.
    with pytest.MonkeyPatch.context() as patches:
        patches.setitem(sys.modules, "fcntl", ModuleType("fcntl"))
        import app.foundation.audit

from app.bullets.service import BulletService
from app.contracts.types import AppError, ErrorCode, Principal, PrincipalId, UserStatus
from app.delivery.service import DeliveryService, DeliveryStatus, ScanStatus
from app.delivery.smtp import MailOutcome
from app.discovery.scan import ScanCoordinator
from app.discovery.scheduler import Scheduler
from app.discovery.sources import Posting, SourceClient, ingest_pasted, replay_fixture
from app.foundation.recovery import BackupManager
from app.foundation.storage import Store, connect
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Listing, ToolIntent
from app.profile.service import ProfileService, Review, Source
from app.shortlist.decisions import Decisions, Observation, merge_observations
from app.shortlist.explanations import explain, validated_listing
from app.shortlist.ranking import classify_posting, posting_time, rank_key
from test_foundation_restart import foundation, principal, synthetic_profile

NOW = datetime(2026, 12, 14, 12, tzinfo=UTC)
FIXTURE = (Path(__file__).parents[1] / "fixtures/listings.json").read_bytes()
PID = synthetic_profile().profile_id
OTHER = Principal(PrincipalId("outsider"))


@pytest.fixture(autouse=True)
def windows_test_volume(monkeypatch):
    """Use synthetic directories on Windows. Leave the Linux CI storage path intact."""
    if sys.platform != "win32":
        return
    from app.foundation import access, recovery, storage

    def check(volume):
        assert volume.root.is_dir() and volume.attest(volume.root) == volume.identity

    def sync(path):
        if not path.is_dir():
            with path.open("r+b") as handle:
                os.fsync(handle.fileno())

    monkeypatch.setattr(access.PrivateVolume, "check", check)
    for module in (storage, recovery):
        monkeypatch.setattr(module, "create_database", lambda path: path.touch(exist_ok=False))
    monkeypatch.setattr(recovery, "_sync", sync)


class Trial:
    """No network. Exercise the real B2 schema, C04 decoders and B3 service."""

    def __init__(self, store, principal):
        self.store = store
        self.user = principal
        self.now = NOW
        self.errors = {}
        self.requests = []
        self.searches = [{"source": source, "query": "Python intern"} for source in ("adzuna", "usajobs")]
        self.invalid_fit = False
        self.pause = None
        self.mail = Mock()
        self.mail.send.return_value = MailOutcome.SENT
        self.adzuna = {
            "id": "az-1", "title": "Analyst", "company": {"display_name": "Test Lab"},
            "location": {"display_name": "NY"}, "description": "Python role",
            "created": "2026-12-14T10:00:00Z", "redirect_url": "https://example.test/a",
        }
        self.usajobs = {
            "MatchedObjectId": "gov-1",
            "MatchedObjectDescriptor": {
                "PositionTitle": "Software intern", "OrganizationName": "Example agency",
                "PositionURI": "https://example.test/b", "PositionLocationDisplay": "DC",
                "QualificationSummary": "Python required", "PublicationStartDate": "2026-12-14",
                "ApplicationCloseDate": "2027-01-15",
            },
        }
        self.bind()

    def bind(self):
        self.delivery = DeliveryService(self.store, self.mail)
        self.client = SourceClient(lambda _: b"synthetic-secret", transport=httpx.MockTransport(self.respond),
                                   clock=lambda: self.now)
        self.scans = ScanCoordinator(self.store, self.delivery, ModelGateway(self), client=self.client,
                                     enabled=frozenset(("usajobs", "adzuna")), clock=lambda: self.now)

    async def generate(self, instruction, data):
        if "searches" in instruction:
            if self.pause:
                await self.pause.wait()
            return json.dumps({"searches": self.searches}).encode()
        sent = json.loads(data)
        assert list(sent["claims"]) == ["python"]
        matches = []
        if "Python" in sent["details"][0]:
            matches.append({"claim_id": "invented" if self.invalid_fit else "python",
                            "detail": 0, "shared_term": "Python"})
        gaps = [0] if "Clearance required" in sent["details"][0] else []
        return json.dumps({"matches": matches, "gaps": gaps, "unknowns": ["work authorization"]}).encode()

    def respond(self, request):
        self.requests.append(request)
        source = "adzuna" if request.url.host == "api.adzuna.com" else "usajobs"
        if source in self.errors:
            return httpx.Response(self.errors[source], headers={"Retry-After": "0"})
        if source == "adzuna":
            return httpx.Response(200, json={"results": [self.adzuna]})
        return httpx.Response(200, json={"SearchResult": {"SearchResultItems": [self.usajobs]}})

    def run(self, inputs=()):
        async def run_and_wait():
            receipt = self.scans.request_scan(self.user, PID, inputs=inputs)
            return await self.scans.wait(self.user, PID, receipt.run_id)
        return asyncio.run(run_and_wait())

    def opt_in(self):
        self.delivery.configure_delivery(self.user, PID, recipient="student@example.test", enabled=True,
                                         expected_revision=0, operation_id="configure")


@pytest.fixture
def trial(foundation, principal):
    store, _, _, _ = foundation
    store.confirm_profile(principal, synthetic_profile(), expected_version=None, operation_id="create")
    return Trial(store, principal)


def test_adapters_capture_actual_evidence_and_default_off_delivery(trial):
    report = trial.run()
    assert report.status == ScanStatus.SUCCEEDED
    first, second = report.shortlist
    assert first.posting.text == trial.adzuna["description"]
    assert first.posting.fetched_at == NOW and first.posting.source_id == "az-1"
    assert (first.freshness, second.freshness) == ("fresh", "unknown")
    assert second.posting.deadline == "2027-01-15" and second.posting.source_id == "gov-1"
    assert second.posting.eligibility == second.posting.work_arrangement == "unknown"
    assert first.support.citations == (("python", ("source-span",), "Python role", "Python"),)
    assert "work authorization" in first.support.unknowns
    assert {r.url.host for r in trial.requests} == {"api.adzuna.com", "data.usajobs.gov"}
    for request in trial.requests:
        assert request.url.scheme == "https" and request.extensions["timeout"]["read"] == 15
        if request.url.host == "api.adzuna.com":
            assert request.url.path == "/v1/api/jobs/us/search/1"
            assert request.url.params["what"] == "Python intern"
        else:
            assert request.url.params["Keyword"] == "Python intern"
            assert request.headers["Authorization-Key"] == "synthetic-secret"
    assert trial.delivery.attempt(trial.user, PID, report.run_id).status == DeliveryStatus.SKIPPED
    assert len(trial.delivery.in_app_result(trial.user, PID, report.run_id).items) == 2
    trial.mail.send.assert_not_called()
    assert "synthetic-secret" not in report.model_dump_json()


@pytest.mark.parametrize("status", list(UserStatus))
def test_decisions_survive_duplicate_refresh_and_restart(trial, status):
    report = trial.run()
    first = report.cards[0]
    assert first.status is None and first.revision == 0
    decision = Decisions(trial.store)
    decision.set_status(trial.user, PID, first.listing_id, status, expected_revision=0, operation_id="save")
    with pytest.raises(AppError, match="conflict"):
        decision.set_status(trial.user, PID, first.listing_id, status, expected_revision=0, operation_id="stale")
    with pytest.raises(AppError, match="not_found"):
        decision.set_status(trial.user, PID, "unknown", status, expected_revision=0, operation_id="fake")
    with pytest.raises(AppError, match="forbidden"):
        trial.scans.report(OTHER, PID)
    trial.store = Store(trial.store.volume, trial.store.audit, trial.store.deletions)
    trial.bind()
    assert trial.scans.report(trial.user, PID).cards[0].status == status
    trial.adzuna["title"] = "Revised title"
    refreshed = trial.run()
    card = refreshed.cards[0]
    assert card.listing_id == first.listing_id and card.status == status and card.revision == 1
    assert card not in refreshed.shortlist
    assert first.listing_id not in [i.listing_id for i in trial.delivery.in_app_result(
        trial.user, PID, refreshed.run_id).items]


def test_replay_and_paste_never_fetch_attribution_or_send_fixture_mail(trial):
    trial.opt_in()
    report = trial.run(replay_fixture(FIXTURE, now=NOW))
    assert [c.freshness for c in report.cards] == ["fresh", "older", "unknown", "unknown"]
    assert all(c.posting.source == "fixture" for c in report.cards)
    assert len(report.shortlist) == 3
    fit = report.shortlist[0].support
    assert fit.unconfirmed == ("Python dashboard work. Clearance required.",)
    assert fit.unknowns == ("work authorization",)
    assert all(c.support.citations[0][0] == "python" for c in report.shortlist)
    assert trial.scans.last_success(trial.user, PID) is None
    trial.mail.send.assert_not_called()
    a = ingest_pasted("Python role", title="Data role", now=NOW, url="https://linkedin.com/jobs/1")
    b = ingest_pasted("Python role", title=" DATA   role ", now=NOW,
                      url="https://LINKEDIN.com/jobs/1/?utm_medium=demo")
    c = ingest_pasted("Accounting", now=NOW)
    result = trial.run((a, b, c))
    assert len(result.cards) == 2 and len(result.shortlist) == 1
    assert any(card.posting.evidence_link.startswith("evidence:") for card in result.cards)
    assert not trial.requests


@pytest.mark.parametrize("text,url", [
    (" ", "https://example.test"), ("https://linkedin.com/jobs/1", None),
    ("www.example.org/job", None), ("Python", "file:///private"),
    ("Python", "https://secret@example.test/"), ("Python", "https://example.test:bad/"),
])
def test_invalid_paste(text, url):
    with pytest.raises(AppError, match="validation"):
        ingest_pasted(text, now=NOW, url=url)


def test_partial_results_keep_stale_evidence_and_do_not_advance_failed_watermark(trial, caplog):
    original = trial.run()
    trial.opt_in()
    trial.now += timedelta(hours=5)
    trial.errors["adzuna"] = 503
    partial = trial.run()
    assert partial.status == ScanStatus.PARTIAL
    assert trial.scans.last_success(trial.user, PID) == NOW
    assert partial.sources[0].last_success == NOW and partial.sources[0].stale
    assert partial.sources[1].last_success == trial.now
    assert any(c.stale and c.posting.fetched_at == NOW for c in partial.cards)
    assert trial.scans.report(trial.user, PID, original.run_id).status == ScanStatus.SUCCEEDED
    assert len(trial.requests) == 5
    assert "Analyst" not in trial.mail.send.call_args.args[2]
    trial.errors["usajobs"] = 401
    failed = trial.run()
    assert failed.status == ScanStatus.FAILED and all(c.stale for c in failed.cards)
    assert trial.mail.send.call_count == 1
    events = [e for e in trial.store.audit.events.values() if e.action.startswith("scan_")]
    assert [e.action for e in events] == ["scan_partial", "scan_failed"]
    assert all(json.loads(e.encode())["level"] == "warning" for e in events)
    assert all(b"Python" not in e.encode() for e in events)
    assert "synthetic-secret" not in caplog.text and "Python" not in caplog.text


def test_queued_fits_keep_their_execution_budget(trial, monkeypatch):
    generate = trial.generate
    explain = trial.scans.gateway.explain
    active = peak = completed = 0

    async def counted(*args):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            return await explain(*args)
        finally:
            active -= 1

    async def delayed(*args):
        nonlocal completed
        await asyncio.sleep(0.1)
        completed += 1
        return await generate(*args)

    # Six waves take longer than one call's deadline. Each individual call fits easily.
    monkeypatch.setattr("app.model_gateway.client.TIMEOUT", 0.4)
    monkeypatch.setattr(trial.scans.gateway, "explain", counted)
    monkeypatch.setattr(trial, "generate", delayed)
    jobs = tuple(Posting(source="fixture", source_id=str(i), title="Analyst", text="Python",
                         fetched_at=NOW) for i in range(12))
    report = trial.run(jobs)
    assert report.status == ScanStatus.SUCCEEDED
    assert len(report.shortlist) == completed == len(jobs)
    assert peak == 2 and active == 0


def test_queued_fit_waits_for_other_gateway_users(trial, monkeypatch):
    async def exercise():
        model = trial.scans.gateway
        profile = synthetic_profile()
        trial.pause = asyncio.Event()
        blockers = [asyncio.create_task(model.plan_tools(profile)) for _ in range(2)]
        await asyncio.sleep(0)
        # The two earlier calls have their own deadlines. Hold both slots past the
        # shorter budget for the new fit, then allow its fast provider call to run.
        monkeypatch.setattr("app.model_gateway.client.TIMEOUT", 0.05)
        fit = asyncio.create_task(model.explain(profile, Listing("job", ("Python required",))))
        await asyncio.sleep(0.12)
        trial.pause.set()
        await asyncio.gather(*blockers)
        assert (await fit).matches

    asyncio.run(exercise())


@pytest.mark.parametrize("source", ["adzuna", "usajobs"])
def test_malformed_rows_keep_same_source_results_and_last_complete_snapshot(trial, source, caplog):
    trial.scans.enabled = frozenset({source})
    original = trial.run()
    trial.now += timedelta(hours=1)
    if source == "adzuna":
        good = dict(trial.adzuna, id="new", description="Python reporting")
        rows = [None, good, dict(good, redirect_url="file:///private"), {"title": "private-bad-row"}]
        payload = {"results": rows}
    else:
        good = dict(trial.usajobs, MatchedObjectId="new")
        rows = [None, good, {"MatchedObjectDescriptor": None}, {"private-bad-row": 42}]
        payload = {"SearchResult": {"SearchResultItems": rows}}
    trial.client.transport = httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    mixed = trial.run()
    assert mixed.status == ScanStatus.PARTIAL
    assert len(mixed.shortlist) == 1 and mixed.shortlist[0].posting.source_id == "new"
    assert not mixed.shortlist[0].stale and not mixed.sources[0].stale
    assert mixed.sources[0].error == ErrorCode.VALIDATION
    assert mixed.sources[0].rejected_count == 3 and mixed.sources[0].last_success == NOW
    assert trial.scans.last_success(trial.user, PID) == NOW
    assert "private-bad-row" not in caplog.text + mixed.model_dump_json()
    published = trial.delivery.in_app_result(trial.user, PID, mixed.run_id)
    assert published.status == ScanStatus.PARTIAL and len(published.items) == 1
    rows.remove(good)
    failed = trial.run()
    assert failed.status == ScanStatus.FAILED and failed.sources[0].stale
    assert failed.sources[0].rejected_count == 3 and failed.sources[0].last_success == NOW
    assert failed.cards[0].stale and failed.cards[0].posting == original.cards[0].posting
    rows.clear()
    empty = trial.run()
    assert empty.status == ScanStatus.SUCCEEDED and not empty.cards
    assert empty.sources[0].rejected_count == 0 and empty.sources[0].last_success == trial.now


def test_malformed_rows_without_cache_keep_other_source_current(trial):
    def respond(request):
        if request.url.host == "api.adzuna.com":
            return httpx.Response(200, json={"results": [{"id": "missing"}, trial.adzuna, 123]})
        return trial.respond(request)

    trial.client.transport = httpx.MockTransport(respond)
    report = trial.run()
    assert report.status == ScanStatus.PARTIAL and len(report.shortlist) == 2
    partial, complete = report.sources
    assert partial.error == ErrorCode.VALIDATION and partial.rejected_count == 2
    assert partial.last_success is None and not partial.stale
    assert complete.last_success == NOW and complete.error is None and complete.rejected_count == 0


def test_repeat_digest_uses_content_not_fetch_time(trial):
    trial.opt_in()
    trial.run()
    trial.now += timedelta(hours=4)
    trial.run()
    assert trial.mail.send.call_count == 1
    trial.adzuna["description"] += " and dashboards"
    trial.run()
    assert trial.mail.send.call_count == 2
    assert "Analyst" in trial.mail.send.call_args.args[2]
    assert "Software intern" not in trial.mail.send.call_args.args[2]


def test_invalid_explanation_keeps_facts_and_empty_result_is_valid(trial):
    trial.invalid_fit = True
    unavailable = trial.run()
    assert unavailable.status == ScanStatus.PARTIAL and not unavailable.shortlist
    assert len(unavailable.cards) == 2 and all(c.support.status == "unavailable" for c in unavailable.cards)
    trial.invalid_fit = False
    result = trial.run((ingest_pasted("Accounting role", now=NOW),))
    assert result.status == ScanStatus.SUCCEEDED and not result.shortlist
    assert result.cards[0].support.status == "no_match"


@pytest.mark.parametrize("source,query", [("linkedin", "job"), ("usajobs", "https://evil.test")])
def test_untrusted_tool_cannot_trigger_network(trial, source, query):
    trial.searches.append({"source": source, "query": query})
    report = trial.run()
    assert report.status == ScanStatus.FAILED
    assert not trial.requests


@pytest.mark.parametrize("code,interval,count,expected", [
    (429, "120", 1, "rate_limited"), (503, "0", 2, "unavailable"),
    (302, "0", 1, "unavailable"), (429, "invalid", 1, "rate_limited"),
])
def test_retry_budget_and_redirects(code, interval, count, expected):
    handler = Mock(side_effect=lambda r: httpx.Response(
        code, headers={"Retry-After": interval, "Location": "https://example.test"}))
    client = SourceClient(lambda _: b"key", transport=httpx.MockTransport(handler))
    with pytest.raises(AppError, match=expected):
        asyncio.run(client.search(ToolIntent(source="adzuna", query="Python")))
    assert handler.call_count == count


def test_source_deadline_and_malformed_payloads(monkeypatch):
    async def delayed(request):
        await asyncio.sleep(5)
    monkeypatch.setattr("app.discovery.sources.SOURCE_TIMEOUT", 0.05)
    for callback, error in [(delayed, "timeout"), (lambda r: httpx.Response(200, content=b"x" * 1_048_577),
                                                   "validation"), (lambda r: httpx.Response(200, json={}),
                                                                   "unavailable")]:
        client = SourceClient(lambda _: b"key", transport=httpx.MockTransport(callback))
        with pytest.raises(AppError, match=error):
            asyncio.run(client.search(ToolIntent(source="adzuna", query="Python")))


def test_verified_tie_break_and_unknown_precision():
    def posting(stamp):
        return Posting(source="fixture", fetched_at=NOW, posted=stamp, title="Analyst", text="Python")
    new = posting("2026-12-14T10:00:00Z")
    old = posting("2026-12-14T09:00:00Z")
    for raw in (None, "2026-12-14", "2026-12-14T11:00", "2026-12-14T09:00:00",
                "2026-12-15T10:00:00Z", "2026-12-14T10:00:00+00:60", "2026-12-14T10:00:00-00:00", "bad"):
        assert posting_time(posting(raw)) is None
    assert rank_key(new, 1, "z", NOW) < rank_key(old, 1, "a", NOW)
    assert rank_key(old, 2, "z", NOW) < rank_key(new, 1, "a", NOW)
    assert rank_key(new, 1, "a", NOW) < rank_key(new, 1, "z", NOW)
    assert classify_posting(NOW - timedelta(hours=72), NOW) == "fresh"
    assert classify_posting(NOW - timedelta(hours=72, seconds=1), NOW) == "older"


def test_one_active_scan_startup_manual_timer_and_close(trial):
    async def lifecycle():
        trial.pause = asyncio.Event()
        timer = Scheduler(trial.scans, trial.user, PID)
        saved, first = timer.start()
        assert saved is None and first.state == "pending"
        assert timer.start() == (None, None)
        assert trial.scans.request_scan(trial.user, PID) == first
        await asyncio.sleep(0)
        assert trial.scans.receipt(trial.user, PID, first.run_id).state == "running"
        trial.now += timedelta(hours=4)
        assert timer.tick().run_id == first.run_id
        assert timer.tick() is None
        with pytest.raises(AppError, match="conflict"):
            trial.scans.request_scan(trial.user, PID, inputs=(ingest_pasted("Python", now=NOW),))
        trial.pause.set()
        await trial.scans.wait(trial.user, PID, first.run_id)
        assert len(trial.requests) == 2
        trial.now += timedelta(hours=4)
        next_run = timer.tick()
        assert next_run.run_id != first.run_id
        await trial.scans.wait(trial.user, PID, next_run.run_id)
        await timer.stop()
        trial.now += timedelta(days=1)
        assert timer.tick() is None and len(trial.requests) == 4
        with pytest.raises(AppError, match="unavailable"):
            trial.scans.request_scan(trial.user, PID)
    asyncio.run(lifecycle())


@pytest.mark.parametrize("state", ["pending", "running"])
def test_restart_interrupts_abandoned_run_and_catches_up_only_when_overdue(trial, state):
    saved = trial.run()
    with connect(trial.store.database) as db:
        db.execute("INSERT INTO discovery_runs(run_id,profile_id,profile_version,trigger_kind,state,started_at)"
                   " VALUES ('abandoned',?,'v1','manual',?,?)", (PID, state, NOW.isoformat()))
    trial.store = Store(trial.store.volume, trial.store.audit, trial.store.deletions)

    async def restart(due):
        trial.bind()
        timer = Scheduler(trial.scans, trial.user, PID)
        report, receipt = timer.start()
        assert report.run_id == saved.run_id
        assert trial.scans.receipt(trial.user, PID, "abandoned").state == "interrupted"
        assert (receipt is not None) == due
        assert timer.start()[1] is None
        if due:
            await trial.scans.wait(trial.user, PID, receipt.run_id)
        await timer.stop()

    trial.now += timedelta(hours=4)
    asyncio.run(restart(False))
    trial.now += timedelta(microseconds=1)
    asyncio.run(restart(True))
    assert len(trial.requests) == 4
    assert trial.scans.last_success(trial.user, PID) == trial.now


def test_shutdown_cancels_inflight_work(trial):
    async def close():
        trial.pause = asyncio.Event()
        timer = Scheduler(trial.scans, trial.user, PID)
        _, receipt = timer.start()
        await asyncio.sleep(0)
        await timer.stop()
        assert trial.scans.receipt(trial.user, PID, receipt.run_id).state == "interrupted"
        assert trial.scans.report(trial.user, PID) is None
        assert not trial.requests
    asyncio.run(close())


def test_profile_change_during_scan_invalidates_old_fit_and_prevents_email(trial):
    trial.opt_in()

    async def update():
        trial.pause = asyncio.Event()
        receipt = trial.scans.request_scan(trial.user, PID)
        await asyncio.sleep(0)
        trial.store.confirm_profile(trial.user, synthetic_profile(version="v2"),
                                    expected_version="v1", operation_id="edit")
        trial.pause.set()
        return await trial.scans.wait(trial.user, PID, receipt.run_id)

    before = asyncio.run(update())
    assert before.profile_version == "v1" and not before.current_profile and not before.shortlist
    trial.mail.send.assert_not_called()
    after = trial.run()
    assert after.current_profile and after.profile_version == "v2" and after.shortlist


def test_publish_failure_rolls_back_b3_and_b4_together_and_releases_lock(trial):
    with connect(trial.store.database) as db:
        db.execute("CREATE TRIGGER fail_cache BEFORE INSERT ON discovery_cache "
                   "BEGIN SELECT RAISE(ABORT, 'failure'); END")
    with pytest.raises(AppError, match="unavailable"):
        trial.run()
    with connect(trial.store.database) as db:
        assert db.execute("SELECT state FROM discovery_runs").fetchall() == [("interrupted",)]
        assert not db.execute("SELECT 1 FROM scan_results").fetchall()
        assert not db.execute("SELECT 1 FROM discovery_keys").fetchall()
        db.execute("DROP TRIGGER fail_cache")
    assert trial.scans.last_success(trial.user, PID) is None
    assert trial.run().shortlist


def test_audit_failure_does_not_publish_partial_scan(trial):
    trial.errors["adzuna"] = 401
    trial.store.audit.fail_once = True
    with pytest.raises(AppError, match="unavailable"):
        trial.run()
    assert trial.scans.report(trial.user, PID) is None
    trial.errors.clear()
    assert trial.run().status == ScanStatus.SUCCEEDED


def test_delete_removes_results_cache_and_aliases(trial):
    trial.run()
    trial.store.delete_profile(trial.user, PID, expected_version="v1", operation_id="remove")
    with connect(trial.store.database) as db:
        for table in ("discovery_runs", "discovery_keys", "discovery_cache", "scan_results"):
            assert not db.execute(f"SELECT 1 FROM {table}").fetchall()


def test_b3_upgrade_requires_verified_snapshot_and_preserves_delivery(trial, monkeypatch):
    original = trial.run()
    store = trial.store
    with connect(store.database) as db:
        db.executescript("DROP TABLE discovery_keys; DROP TABLE discovery_cache; "
                         "DROP TABLE discovery_runs; PRAGMA user_version=2;")
    manager = BackupManager(store.deletions, b"b" * 32)
    with monkeypatch.context() as context:
        context.setattr(manager, "verify", Mock(side_effect=AppError(ErrorCode.UNAVAILABLE)))
        with pytest.raises(AppError, match="unavailable"):
            manager.upgrade_discovery_schema(store)
        manager.verify.assert_called_once()
    with connect(store.database) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
        assert db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('discovery_runs','discovery_keys','discovery_cache')"
        ).fetchall() == []
    manager.upgrade_discovery_schema(store)
    store.upgrade_discovery_schema(lambda: pytest.fail("unexpected second upgrade"))
    with connect(store.database) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
    assert trial.delivery.in_app_result(trial.user, PID, original.run_id).items
    assert trial.run().shortlist


@pytest.mark.parametrize("source", ["fixture", "paste"])
def test_live_requests_do_not_join_local_runs_and_timer_remains_due(trial, source):
    trial.run()

    async def overlap():
        scheduler = Scheduler(trial.scans, trial.user, PID)
        scheduler.start()
        trial.now += timedelta(hours=4)
        job = Posting(source=source, title="Analyst", text="Python", fetched_at=trial.now)
        local = trial.scans.request_scan(trial.user, PID, inputs=(job,))
        with pytest.raises(AppError, match="conflict"):
            trial.scans.request_scan(trial.user, PID)
        await asyncio.sleep(0)
        with pytest.raises(AppError, match="conflict"):
            scheduler.tick()
        await trial.scans.wait(trial.user, PID, local.run_id)
        live = scheduler.tick()
        assert live and live.run_id != local.run_id
        assert trial.scans.request_scan(trial.user, PID) == live
        await trial.scans.wait(trial.user, PID, live.run_id)
        assert scheduler.tick() is None
        await scheduler.stop()
    asyncio.run(overlap())


def test_new_version_cannot_join_old_run(trial):
    async def overlap():
        first = trial.scans.request_scan(trial.user, PID)
        trial.store.confirm_profile(trial.user, synthetic_profile(version="v2"),
                                    expected_version="v1", operation_id="edit")
        with pytest.raises(AppError, match="conflict"):
            trial.scans.request_scan(trial.user, PID)
        await trial.scans.wait(trial.user, PID, first.run_id)
        second = trial.scans.request_scan(trial.user, PID)
        assert second.run_id != first.run_id and second.profile_version == "v2"
        await trial.scans.wait(trial.user, PID, second.run_id)
    asyncio.run(overlap())


def test_orphan_after_temporary_storage_loss_is_recovered_on_next_request(trial, monkeypatch):
    async def lose_storage():
        trial.pause = asyncio.Event()
        first = trial.scans.request_scan(trial.user, PID)
        await asyncio.sleep(0)
        assert trial.scans.receipt(trial.user, PID, first.run_id).state == "running"
        with monkeypatch.context() as patch:
            patch.setattr(trial.store, "profile_transaction", Mock(side_effect=AppError(ErrorCode.UNAVAILABLE)))
            trial.pause.set()
            await trial.scans._tasks[first.run_id]
        assert trial.scans.receipt(trial.user, PID, first.run_id).state == "running"
        second = trial.scans.request_scan(trial.user, PID)
        assert second.run_id != first.run_id
        assert trial.scans.receipt(trial.user, PID, first.run_id).state == "interrupted"
        assert trial.scans.request_scan(trial.user, PID) == second
        assert (await trial.scans.wait(trial.user, PID, second.run_id)).shortlist
    asyncio.run(lose_storage())


def test_shutdown_drains_delivery_before_reservation(trial, monkeypatch):
    trial.opt_in()
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    deliver = trial.delivery.deliver

    def held(*args):
        entered.set()
        assert release.wait(5)
        try:
            return deliver(*args)
        finally:
            finished.set()

    async def close():
        trial.scans.request_scan(trial.user, PID)
        assert await asyncio.to_thread(entered.wait, 5)
        stopping = asyncio.create_task(trial.scans.shutdown(trial.user, PID))
        try:
            done, _ = await asyncio.wait({stopping}, timeout=0.1)
            assert not done
            with pytest.raises(AppError, match="unavailable"):
                trial.scans.request_scan(trial.user, PID)
        finally:
            release.set()
            await asyncio.wait_for(stopping, timeout=5)
        assert finished.is_set() and trial.mail.send.call_count == 1

    monkeypatch.setattr(trial.delivery, "deliver", held)
    asyncio.run(close())


def test_publication_time_drives_stored_freshness_and_delivery(trial, monkeypatch):
    trial.adzuna["created"] = (NOW - timedelta(hours=72)).isoformat()
    generate = trial.generate

    async def slow_fit(instruction, data):
        if "searches" not in instruction:
            trial.now = NOW + timedelta(seconds=1)
        return await generate(instruction, data)

    monkeypatch.setattr(trial, "generate", slow_fit)
    report = trial.run()
    with connect(trial.store.database) as db:
        raw, = db.execute("SELECT report FROM discovery_runs WHERE run_id=?", (report.run_id,)).fetchone()
    assert json.loads(raw)["cards"][0]["freshness"] == "older"
    assert report.cards[0].freshness == "older"
    assert "older" in trial.delivery.in_app_result(trial.user, PID, report.run_id).items[0].summary


def test_short_restart_preserves_original_due_time(trial):
    trial.run()
    trial.now += timedelta(hours=3)

    async def restart():
        scheduler = Scheduler(trial.scans, trial.user, PID)
        saved, receipt = scheduler.start()
        assert saved and receipt is None
        trial.now += timedelta(minutes=59)
        assert scheduler.tick() is None
        trial.now += timedelta(minutes=1)
        run = scheduler.tick()
        assert run and scheduler.tick() is None
        await trial.scans.wait(trial.user, PID, run.run_id)
        await scheduler.stop()
    asyncio.run(restart())


def test_extraction_deadline_includes_wait_for_shared_capacity(trial, monkeypatch):
    async def blocked():
        trial.pause = asyncio.Event()
        model = trial.scans.gateway
        blockers = [asyncio.create_task(model.plan_tools(synthetic_profile())) for _ in range(2)]
        await asyncio.sleep(0)
        monkeypatch.setattr("app.model_gateway.client.TIMEOUT", 0.05)
        try:
            with pytest.raises(AppError, match="timeout"):
                await asyncio.wait_for(model.extract(("Built a Python dashboard.",)), timeout=1)
        finally:
            trial.pause.set()
            await asyncio.gather(*blockers)
    asyncio.run(blocked())


@pytest.mark.parametrize("reverse", [False, True])
def test_persisted_fallback_cannot_move_to_another_requisition(trial, reverse):
    a = Posting(source="fixture", source_id="A", title="Analyst", employer="Lab", text="Python", fetched_at=NOW)
    b = a.model_copy(update={"source_id": "B"})
    trial.run((a, b))
    Decisions(trial.store).set_status(trial.user, PID, a.listing_id, UserStatus.SAVED,
                                      expected_revision=0, operation_id="save-A")
    rows = (a.model_copy(update={"source_id": None}), b)
    refreshed = trial.run(rows[::-1] if reverse else rows)
    assert {c.listing_id: c.status for c in refreshed.cards} == {
        a.listing_id: UserStatus.SAVED, b.listing_id: None,
    }


@pytest.mark.parametrize("language", ["C++", "C#"])
def test_technical_token_boundaries_do_not_invent_c_matches(language):
    text = "x" * 3998 + f" {language} required."
    job = ingest_pasted(text, now=NOW)
    listing = validated_listing(job.listing_id, job)
    assert "".join(listing.details) == text and all(len(part) <= 4000 for part in listing.details)
    assert any(language in part for part in listing.details)
    profile = synthetic_profile()
    original = profile.claims[0]
    claim = replace(original, text="Used C.", evidence=(replace(original.evidence[0], excerpt="Used C."),))
    profile = replace(profile, claims=(claim,))
    proposal = {"matches": [{"claim_id": claim.id, "detail": 1, "shared_term": "C"}],
                "gaps": [], "unknowns": []}
    gateway = ModelGateway(Mock(generate=AsyncMock(return_value=json.dumps(proposal).encode())))
    with pytest.raises(AppError, match="validation"):
        asyncio.run(explain(gateway, profile, listing.id, job))
    text = f"Used {language}."
    claim = replace(original, text=text, evidence=(replace(original.evidence[0], excerpt=text),))
    proposal["matches"][0]["shared_term"] = language
    gateway = ModelGateway(Mock(generate=AsyncMock(return_value=json.dumps(proposal).encode())))
    fit = asyncio.run(explain(gateway, replace(profile, claims=(claim,)), listing.id, job))
    assert fit.status == "supported" and fit.citations[0][2] == listing.details[1]


def test_oversized_token_preserves_facts_without_splitting_evidence(trial):
    job = ingest_pasted("Python " + "x" * 4001, now=NOW)
    report = trial.run((job,))
    assert report.status == ScanStatus.PARTIAL and not report.shortlist
    assert report.cards[0].posting.text == job.text
    with pytest.raises(AppError, match="validation"):
        trial.scans.selected_listing(trial.user, PID, report.run_id, report.cards[0].listing_id)


def test_international_shortlist_and_utf8_size_limit(trial):
    title = "数" * 300
    trial.adzuna.update(title=title, company={"display_name": title}, location={"display_name": title})
    trial.usajobs["MatchedObjectDescriptor"].update(PositionTitle=title, OrganizationName=title,
                                                   PositionLocationDisplay=title)

    def respond(request):
        if request.url.host == "api.adzuna.com":
            rows = [dict(trial.adzuna, id=str(i)) for i in range(25)]
            return httpx.Response(200, json={"results": rows})
        rows = [dict(trial.usajobs, MatchedObjectId=str(i)) for i in range(25)]
        return httpx.Response(200, json={"SearchResult": {"SearchResultItems": rows}})

    trial.client.transport = httpx.MockTransport(respond)
    report = trial.run()
    assert len(report.shortlist) == 50
    result = trial.delivery.in_app_result(trial.user, PID, report.run_id)
    assert len(result.items) == 50 and all(item.title == title for item in result.items)
    with connect(trial.store.database) as db:
        raw, = db.execute("SELECT items FROM scan_results WHERE run_id=?", (report.run_id,)).fetchone()
        assert title in raw and len(raw.encode()) <= 262_144
    oversized = tuple(replace(item, summary="数" * 2000) for item in result.items)
    with pytest.raises(AppError, match="validation"):
        trial.delivery.save_result(trial.user, replace(result, run_id="oversize", items=oversized))

    # Large valid URLs can exceed even the compact UTF-8 limit. Retain every
    # complete listing in the report and every recommendation in the digest.
    url = "https://example.test/" + "数" * 2000
    trial.adzuna["redirect_url"] = url
    trial.usajobs["MatchedObjectDescriptor"]["PositionURI"] = url
    refreshed = trial.run()
    assert refreshed.status == ScanStatus.SUCCEEDED and len(refreshed.shortlist) == 50
    assert all(card.posting.url == url for card in refreshed.shortlist)
    compact = trial.delivery.in_app_result(trial.user, PID, refreshed.run_id)
    assert [item.listing_id for item in compact.items] == [c.listing_id for c in refreshed.shortlist]
    assert all(item.url is None and "in app" in item.summary for item in compact.items)


def test_existing_ascii_escaped_delivery_replay_is_idempotent(trial):
    report = trial.run()
    result = trial.delivery.in_app_result(trial.user, PID, report.run_id)
    legacy = json.dumps([asdict(i) for i in result.items], ensure_ascii=True, separators=(",", ":"))
    with connect(trial.store.database) as db:
        db.execute("UPDATE scan_results SET items=? WHERE run_id=?", (legacy, result.run_id))
    trial.delivery.save_result(trial.user, result, on_insert=lambda *_: pytest.fail("duplicate"))
    with pytest.raises(AppError, match="conflict"):
        trial.delivery.save_result(trial.user, replace(result, items=result.items[::-1]))


def test_disabled_source_and_empty_replay_never_dispatch(trial):
    with pytest.raises(AppError, match="validation"):
        replay_fixture(b"[]", now=NOW)
    trial.scans.enabled = frozenset({"usajobs"})
    assert len(trial.run().cards) == 1
    assert [r.url.host for r in trial.requests] == ["data.usajobs.gov"]


def test_unauthorized_profile_cannot_dispatch_or_view_a_run(trial):
    async def attempt():
        with pytest.raises(AppError, match="forbidden"):
            trial.scans.request_scan(OTHER, PID)
    asyncio.run(attempt())
    assert not trial.requests
    report = trial.run()
    with pytest.raises(AppError, match="forbidden"):
        trial.scans.receipt(OTHER, PID, report.run_id)
    with pytest.raises(AppError, match="forbidden"):
        Decisions(trial.store).set_status(OTHER, PID, report.cards[0].listing_id, UserStatus.HIDDEN,
                                          expected_revision=0, operation_id="deny")


def test_distinct_requisitions_and_conflicting_dates(trial):
    a = Posting(source="fixture", source_id="A", title="Intern", employer="Example", text="Python",
                posted="2026-12-14T02:00:00Z", fetched_at=NOW)
    b = a.model_copy(update={"source_id": "B"})
    conflict = a.model_copy(update={"posted": "2026-12-14T01:00:00Z"})
    cards = trial.run((a, b, conflict)).cards
    assert [(c.posting.source_id, c.freshness) for c in cards] == [("B", "fresh"), ("A", "unknown")]


def test_source_id_appears_after_save_then_disappears(trial):
    source_id = trial.adzuna.pop("id")
    first = trial.run().cards[0]
    Decisions(trial.store).set_status(trial.user, PID, first.listing_id, UserStatus.SAVED,
                                      expected_revision=0, operation_id="save")
    trial.adzuna["id"] = source_id
    current = trial.run().cards[0]
    assert current.listing_id == first.listing_id and current.status == UserStatus.SAVED
    trial.adzuna.pop("id")
    assert trial.run().cards[0].status == UserStatus.SAVED


def test_known_exclusion_and_absent_information_are_distinct(trial):
    job = Posting(source="fixture", source_id="a", title="Intern", text="Python", fetched_at=NOW)
    excluded = job.model_copy(update={"source_id": "b", "eligibility": "ineligible"})
    result = trial.run((job, excluded))
    assert len(result.shortlist) == 1 and result.shortlist[0].posting.eligibility == "unknown"
    assert next(c for c in result.cards if c.posting == excluded).support.status == "excluded"


@seed(3259)
@settings(max_examples=60, print_blob=True)
@given(st.lists(st.integers(1, 8), min_size=1, max_size=25))
def test_repeated_ids_are_idempotent_after_alias_persistence(ids):
    observations = [Observation(Posting(source="fixture", source_id=str(i), title="Intern",
                                        text="Python", fetched_at=NOW)) for i in ids]
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE discovery_keys(profile_id, alias, listing_id, PRIMARY KEY(profile_id,alias))")
        merged, aliases = merge_observations(db, PID, observations)
        db.executemany("INSERT INTO discovery_keys VALUES (?,?,?)", [(PID, a, k) for a, k in aliases.items()])
        repeated, _ = merge_observations(db, PID, list(reversed(observations)))
    assert len(merged) == len(set(ids))
    assert merged == repeated


def test_selected_listing_uses_authorized_run_and_exact_spans(trial):
    text = "Python " + "x" * 3993 + "Data analysis."
    report = trial.run((ingest_pasted(text, now=NOW),))
    key = report.cards[0].listing_id
    select = trial.scans.selected_listing
    listing = select(trial.user, PID, report.run_id, key)
    assert listing.id == key and "".join(listing.details) == text
    assert all(len(part) <= 4000 for part in listing.details)
    assert "x" * 3993 + "Data" in listing.details[1]
    assert listing.details[0] == report.cards[0].support.citations[0][2]
    with pytest.raises(AppError, match="forbidden"):
        select(OTHER, PID, report.run_id, key)
    with pytest.raises(AppError, match="not_found"):
        select(trial.user, PID, trial.run().run_id, key)
    with pytest.raises(AppError, match="not_found"):
        select(trial.user, PID, report.run_id, "forged")
    with pytest.raises(AppError, match="validation"):
        select(trial.user, PID, report.run_id, "bad id")
    trial.store.confirm_profile(trial.user, synthetic_profile(version="v2"),
                                expected_version="v1", operation_id="edit")
    with pytest.raises(AppError, match="conflict"):
        select(trial.user, PID, report.run_id, key)


def test_selected_listing_keeps_canonical_id_when_provider_id_appears(trial):
    trial.adzuna.pop("id")
    initial = trial.run()
    key = initial.cards[0].listing_id
    Decisions(trial.store).set_status(trial.user, PID, key, UserStatus.SAVED,
                                      expected_revision=0, operation_id="save")
    trial.adzuna["id"] = "new-id"
    trial.adzuna["description"] = "Python and SQL."
    latest = trial.run()
    assert latest.cards[0].posting.listing_id != key
    trial.store = Store(trial.store.volume, trial.store.audit, trial.store.deletions)
    trial.bind()
    select = trial.scans.selected_listing
    assert select(trial.user, PID, initial.run_id, key) == Listing(key, ("Python role",))
    assert select(trial.user, PID, latest.run_id, key) == Listing(key, ("Python and SQL.",))


def test_b4_selection_to_b5_review_and_reopen(trial):
    base = synthetic_profile()
    claim = base.claims[0]
    bullet = replace(claim, is_resume_bullet=True, evidence=(replace(
        claim.evidence[0], source_ref="text:1:resume"),))
    profile = replace(base, id="v2", claims=(bullet,))
    trial.store.confirm_profile(trial.user, profile, expected_version="v1", operation_id="confirm")
    report = trial.run()
    key = report.shortlist[0].listing_id
    selected = trial.scans.selected_listing(trial.user, PID, report.run_id, key)
    provider = Mock(generate=AsyncMock(return_value=b'{"claim_ids":["python"]}'))
    service = BulletService(trial.store, ModelGateway(provider))
    preview = asyncio.run(service.propose(trial.user, PID, selected))
    assert json.loads(provider.generate.call_args.args[1])["details"] == [trial.adzuna["description"]]
    assert preview.bullets == (bullet,) and preview.order.listing_id == key
    assert service.saved(trial.user, PID, key) is None
    service.decide(trial.user, preview.id, accept=False)
    assert service.saved(trial.user, PID, key) is None
    assert trial.store.confirmed_profile(trial.user, PID) == profile
    accepted = asyncio.run(service.propose(trial.user, PID, selected))
    service.decide(trial.user, accepted.id, accept=True)
    trial.store = Store(trial.store.volume, trial.store.audit, trial.store.deletions)
    trial.bind()
    trial.now += timedelta(hours=4)
    refreshed = trial.run()
    current = trial.scans.selected_listing(trial.user, PID, refreshed.run_id, key)
    reopened = BulletService(trial.store, service.gateway)
    assert reopened.saved(trial.user, PID, current.id) == accepted.order
    assert reopened.saved(trial.user, PID, refreshed.cards[1].listing_id) is None
    stale = asyncio.run(reopened.propose(trial.user, PID, current))
    trial.store.confirm_profile(trial.user, replace(profile, id="v3"),
                                expected_version="v2", operation_id="revise")
    with pytest.raises(AppError, match="conflict"):
        reopened.decide(trial.user, stale.id, accept=True)
    assert reopened.saved(trial.user, PID, key) == accepted.order


@pytest.mark.parametrize("first", ["discovery", "bullets"])
def test_b4_and_b5_verified_upgrades_in_either_order(trial, first):
    with connect(trial.store.database) as db:
        db.executescript("DROP TABLE discovery_keys; DROP TABLE discovery_cache; DROP TABLE discovery_runs;"
                         "DROP TABLE bullet_arrangements; PRAGMA user_version=2;")
    manager = BackupManager(trial.store.deletions, b"k" * 32)
    upgrades = [manager.upgrade_discovery_schema, manager.upgrade_bullet_schema]
    if first == "bullets":
        upgrades.reverse()
    for upgrade in upgrades * 2:
        upgrade(trial.store)
    with connect(trial.store.database) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (3,)
        assert db.execute("SELECT COUNT(*) FROM bullet_arrangements").fetchone() == (0,)
    assert len(list(manager.ledger.volume.root.glob("*/manifest.json"))) == 2
    assert trial.run().shortlist


def test_us12_confirm_select_review_and_reopen(foundation, principal):
    """Exercise real B2 IDs, original evidence, B4 selection and B5 decisions."""
    store, ledger, audit, _ = foundation
    dashboard, query = "Built a Python dashboard.", "Wrote weekly SQL queries."
    education, rejected = "Education: Information Science", "Maintained a student website."
    sources = (Source("text", f"- {dashboard}\n{education}".encode()),
               Source("text", f"- {query}\n- {rejected}".encode()))
    provider = Mock(generate=AsyncMock())
    gateway = ModelGateway(provider)
    profiles = ProfileService(store, gateway)
    provider.generate.return_value = json.dumps({"claims": [
        {"source": i, "excerpt": text, "fact_key": None}
        for i, text in ((0, dashboard), (0, education), (1, query), (1, rejected))
    ]}).encode()
    draft = asyncio.run(profiles.propose_profile(principal, PID, sources))
    original = {c.text: c for c in draft.claims}
    ids = {text: c.id for text, c in original.items()}
    reviews = tuple(Review(c.id, "reject" if c.text == rejected else "accept") for c in draft.claims)
    confirmed = profiles.confirm_profile(principal, draft.id, reviews, expected_version=None,
                                         operation_id="confirm-us12")
    provider.generate.return_value = json.dumps({
        "matches": [{"claim_id": ids[dashboard], "detail": 0, "shared_term": "Python"}],
        "gaps": [], "unknowns": [],
    }).encode()
    scans = ScanCoordinator(store, DeliveryService(store, Mock()), gateway, clock=lambda: NOW)
    job = ingest_pasted("Python and SQL reporting", now=NOW)

    async def select():
        run = scans.request_scan(principal, PID, inputs=(job,))
        report = await scans.wait(principal, PID, run.run_id)
        return scans.selected_listing(principal, PID, run.run_id, report.shortlist[0].listing_id)

    listing = asyncio.run(select())
    service = BulletService(store, gateway)

    def request(order):
        provider.generate.return_value = json.dumps({"claim_ids": order}).encode()
        return asyncio.run(service.propose(principal, PID, listing))

    def reopen(expected):
        reopened = Store(store.volume, audit, ledger)
        assert reopened.confirmed_profile(principal, PID) == confirmed
        fresh = BulletService(reopened, gateway)
        assert fresh.saved(principal, PID, listing.id) == expected
        return fresh

    baseline = request([ids[dashboard]])
    reopen(None)
    service.decide(principal, baseline.id, accept=True)
    for bad in (["invented"], [ids[query], ids[query]], [ids[rejected]], [ids[education]]):
        with pytest.raises(AppError, match="validation"):
            request(bad)
        reopen(baseline.order)

    order = [ids[query], ids[dashboard]]
    preview = request(order)
    sent = json.loads(provider.generate.call_args.args[1])
    assert sent["claims"] == {ids[query]: query, ids[dashboard]: dashboard}
    assert sent["details"] == [job.text]
    assert preview.order.claim_ids == tuple(order) and preview.order.version == confirmed.id
    assert [c.text for c in preview.bullets] == [query, dashboard]
    for bullet in preview.bullets:
        assert bullet.evidence == original[bullet.text].evidence
        assert bullet.evidence[0].excerpt == bullet.text
    restarted = reopen(baseline.order)
    with pytest.raises(AppError, match="not_found"):
        restarted.decide(principal, preview.id, accept=True)
    service.decide(principal, preview.id, accept=False)
    reopen(baseline.order)
    accepted = request(order)
    service.decide(principal, accepted.id, accept=True)
    reopen(accepted.order)
