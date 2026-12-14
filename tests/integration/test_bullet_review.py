import asyncio
import json
from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest

from app.bullets.service import BulletService
from app.contracts.types import AppError, ConfirmedClaim, Evidence, Principal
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
