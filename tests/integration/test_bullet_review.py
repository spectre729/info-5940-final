import asyncio
import json
from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest

from app.bullets.service import BulletService
from app.contracts.types import AppError, ConfirmedClaim, ErrorCode, Evidence, Principal
from app.foundation.recovery import BackupManager
from app.foundation.storage import Store, connect
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Listing
from test_foundation_restart import foundation, principal, synthetic_profile


@pytest.fixture
def setup(foundation, principal):
    store, ledger, audit, _ = foundation
    claims = tuple(
        ConfirmedClaim(key, text, (Evidence(key, "text:1:resume", text),), is_resume_bullet=True)
        for key, text in (("queries", "Wrote SQL queries."), ("dashboard", "Built a dashboard."))
    )
    profile = replace(synthetic_profile(), claims=claims)
    store.confirm_profile(principal, profile, expected_version=None, operation_id="create")
    provider = Mock(generate=AsyncMock())
    return BulletService(store, ModelGateway(provider)), provider, profile


def propose(setup, principal, ids, listing="reporting"):
    service, provider, profile = setup
    provider.generate.return_value = json.dumps({"claim_ids": ids}).encode()
    return asyncio.run(service.propose(principal, profile.profile_id, Listing(listing, ("Use SQL.",))))


def test_accept_preview_reject_and_reopen(setup, principal, foundation):
    service, _, profile = setup
    store, ledger, audit, _ = foundation
    first = propose(setup, principal, ["dashboard"])
    assert service.saved(principal, profile.profile_id, "reporting") is None
    service.decide(principal, first.id, accept=True)
    preview = propose(setup, principal, ["queries", "dashboard"])
    assert preview.bullets == profile.claims
    with pytest.raises(AppError, match="forbidden"):
        service.decide(Principal("other"), preview.id, accept=True)
    service.decide(principal, preview.id, accept=False)
    with pytest.raises(AppError, match="not_found"):
        service.decide(principal, preview.id, accept=True)
    reopened = BulletService(Store(store.volume, audit, ledger), service.gateway)
    assert reopened.saved(principal, profile.profile_id, "reporting") == first.order
    assert reopened.saved(principal, profile.profile_id, "other-job") is None
    accepted = propose(setup, principal, ["queries", "dashboard"])
    service.decide(principal, accepted.id, accept=True)
    assert reopened.saved(principal, profile.profile_id, "reporting") == accepted.order
    assert reopened.store.confirmed_profile(principal, profile.profile_id) == profile


def test_concurrent_and_stale_profile_proposals(setup, principal):
    service, _, profile = setup
    first = propose(setup, principal, ["dashboard"])
    competing = propose(setup, principal, ["queries"])
    service.decide(principal, first.id, accept=True)
    with pytest.raises(AppError, match="conflict"):
        service.decide(principal, competing.id, accept=True)
    stale = propose(setup, principal, ["queries"])
    service.store.confirm_profile(principal, replace(profile, id="v2"), expected_version=profile.id,
                                  operation_id="revise")
    with pytest.raises(AppError, match="conflict"):
        service.decide(principal, stale.id, accept=True)
    assert service.saved(principal, profile.profile_id, "reporting") == first.order


def test_migrate_existing_delivery_store(setup, principal, foundation):
    service, _, profile = setup
    store, ledger, _, _ = foundation
    with connect(store.database) as db:
        db.executescript("DROP TABLE bullet_arrangements; PRAGMA user_version = 2;")
    manager = BackupManager(ledger, b"k" * 32)
    manager.upgrade_bullet_schema(store)
    manager.upgrade_bullet_schema(store)
    (backup,) = ledger.volume.root.glob("*/manifest.json")
    manager.verify(backup.parent.name)
    assert store.confirmed_profile(principal, profile.profile_id) == profile
    assert service.saved(principal, profile.profile_id, "reporting") is None


@pytest.mark.parametrize("change", ["profile", "accepted_order"])
def test_change_while_waiting_for_model_does_not_issue_stale_preview(setup, principal, change):
    service, provider, profile = setup
    competing = propose(setup, principal, ["queries"])

    async def change_during_call(*args):
        if change == "profile":
            service.store.confirm_profile(principal, replace(profile, id="v2"),
                                          expected_version=profile.id, operation_id="edit")
        else:
            service.decide(principal, competing.id, accept=True)
        return b'{"claim_ids":["dashboard"]}'

    provider.generate.side_effect = change_during_call
    with pytest.raises(AppError, match="conflict"):
        propose(setup, principal, ["dashboard"])
    expected = None if change == "profile" else competing.order
    assert service.saved(principal, profile.profile_id, "reporting") == expected


def test_stale_rejection_and_expiry_leave_profile_and_order_untouched(setup, principal, monkeypatch):
    service, _, profile = setup
    clock = 0
    monkeypatch.setattr("app.bullets.service.monotonic", lambda: clock)
    expired = propose(setup, principal, ["queries"])
    clock = 900
    with pytest.raises(AppError, match="conflict"):
        service.decide(principal, expired.id, accept=True)
    stale = propose(setup, principal, ["dashboard"])
    revised = replace(profile, id="v2")
    service.store.confirm_profile(principal, revised, expected_version=profile.id, operation_id="edit")
    with pytest.raises(AppError, match="conflict"):
        service.decide(principal, stale.id, accept=False)
    assert service.saved(principal, profile.profile_id, "reporting") is None
    assert service.store.confirmed_profile(principal, profile.profile_id) == revised


def test_accept_requires_explicit_decision_and_audit_receipt(setup, principal, foundation):
    service, _, profile = setup
    _, _, audit, _ = foundation
    preview = propose(setup, principal, ["dashboard", "queries"])
    with pytest.raises(AppError, match="validation"):
        service.decide(principal, preview.id, accept=1)
    audit.fail_once = True
    with pytest.raises(AppError, match="unavailable"):
        service.decide(principal, preview.id, accept=True)
    assert service.saved(principal, profile.profile_id, "reporting") is None
    service.decide(principal, preview.id, accept=True)
    assert service.saved(principal, profile.profile_id, "reporting") == preview.order
    assert service.store.confirmed_profile(principal, profile.profile_id) == profile
    assert audit.events[preview.id].action == "accept_arrangement"
    assert b"dashboard" not in audit.events[preview.id].encode()


@pytest.mark.parametrize("bad_order", ['["queries","queries"]', '["invented"]', 'null', '{'])
def test_corrupt_saved_order_fails_closed(setup, principal, bad_order):
    service, _, profile = setup
    accepted = propose(setup, principal, ["queries"])
    service.decide(principal, accepted.id, accept=True)
    with connect(service.store.database) as db:
        db.execute("UPDATE bullet_arrangements SET claim_ids=?", (bad_order,))
    with pytest.raises(AppError, match="unavailable"):
        service.saved(principal, profile.profile_id, "reporting")


def test_b5_upgrade_stops_before_install_on_failed_verification(setup, foundation, monkeypatch):
    store, ledger, _, _ = foundation
    with connect(store.database) as db:
        db.executescript("DROP TABLE bullet_arrangements; PRAGMA user_version=2;")
    manager = BackupManager(ledger, b"k" * 32)
    monkeypatch.setattr(manager, "verify", Mock(side_effect=AppError(ErrorCode.UNAVAILABLE)))
    with pytest.raises(AppError, match="unavailable"):
        manager.upgrade_bullet_schema(store)
    manager.verify.assert_called_once()
    with connect(store.database) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
        assert db.execute("SELECT name FROM sqlite_master WHERE name='bullet_arrangements'").fetchone() is None
