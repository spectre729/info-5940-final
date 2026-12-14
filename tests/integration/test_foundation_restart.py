import json

import pytest

from app.contracts.types import (
    AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId, ListingId,
    OperationId, Principal, PrincipalId, ProfileId, ProfileVersion, UserStatus, VersionId,
)
from app.foundation.access import PrivateVolume
from app.foundation.audit import AuditEvent
from app.foundation.recovery import DeletionLedger
from app.foundation.storage import Store


class SyntheticAudit:
    def __init__(self):
        self.events = {}
        self.fail_once = False

    def append(self, event):
        previous = self.events.setdefault(event.operation_id, event)
        assert previous == event
        if self.fail_once:
            self.fail_once = False
            raise AppError(ErrorCode.UNAVAILABLE, event.operation_id)


@pytest.fixture
def foundation(tmp_path):
    def open_volume(name):
        root = tmp_path / name
        root.mkdir(mode=0o700)
        return PrivateVolume.open(root, tmp_path / "checkout", lambda _root: name)

    volume = open_volume("primary")
    ledger = DeletionLedger(open_volume("recovery"), open_volume("checkpoint"), initialize=True)
    audit = SyntheticAudit()
    store = Store(volume, audit, ledger, initialize=True)
    return store, ledger, audit, open_volume


@pytest.fixture
def principal():
    return Principal(PrincipalId("local-student"))


def synthetic_profile(name="kyra", version="v1"):
    evidence = Evidence(EvidenceId("source-span"), "synthetic resume", "Built a Python dashboard.")
    claim = ConfirmedClaim(ClaimId("python"), "Built a Python dashboard.", (evidence,))
    return ProfileVersion(ProfileId(name), VersionId(version), (claim,))


def test_restart_retains_profile_source_and_listing_decisions(foundation, principal):
    store, ledger, audit, _ = foundation
    source = synthetic_profile()
    store.confirm_profile(principal, source, expected_version=None, operation_id=OperationId("create"))
    listing = ListingId("listing")
    saved = store.set_status(
        principal, source.profile_id, listing, UserStatus.SAVED,
        expected_revision=0, operation_id=OperationId("save"),
    )

    reopened = Store(store.volume, audit, ledger)
    assert reopened.confirmed_profile(principal, source.profile_id) == source
    assert reopened.listing_decision(principal, source.profile_id, listing) == saved
    with pytest.raises(AppError, match="conflict"):
        reopened.set_status(
            principal, source.profile_id, listing, UserStatus.HIDDEN,
            expected_revision=0, operation_id=OperationId("stale"),
        )
    assert reopened.listing_decision(principal, source.profile_id, listing) == saved


def test_lost_audit_receipt_needs_reconciliation_before_mutation(foundation, principal):
    store, ledger, audit, _ = foundation
    profile = synthetic_profile()
    audit.fail_once = True
    operation_id = OperationId("confirm")
    with pytest.raises(AppError, match="unavailable"):
        store.confirm_profile(principal, profile, expected_version=None, operation_id=operation_id)
    with pytest.raises(AppError, match="not_found"):
        store.confirmed_profile(principal, profile.profile_id)

    reopened = Store(store.volume, audit, ledger)
    reopened.confirm_profile(principal, profile, expected_version=None, operation_id=operation_id)
    assert reopened.confirm_profile(principal, profile, expected_version=None, operation_id=operation_id) == profile
    assert reopened.confirmed_profile(principal, profile.profile_id) == profile
    assert list(audit.events) == [operation_id]
    assert profile.claims[0].text.encode() not in audit.events[operation_id].encode()


def test_store_preserves_revision_and_owner(foundation, principal):
    store, _, audit, _ = foundation
    profile = synthetic_profile()
    store.confirm_profile(principal, profile, expected_version=None, operation_id=OperationId("create"))
    with pytest.raises(AppError, match="forbidden"):
        store.confirmed_profile(Principal(PrincipalId("other")), profile.profile_id)
    revised = synthetic_profile(version="v2")
    store.confirm_profile(principal, revised, expected_version=profile.id, operation_id=OperationId("update"))
    with pytest.raises(AppError, match="conflict"):
        store.delete_profile(principal, profile.profile_id, expected_version=profile.id, operation_id=OperationId("stale"))
    assert store.confirmed_profile(principal, revised.profile_id) == revised
    store.delete_profile(principal, profile.profile_id, expected_version=revised.id, operation_id=OperationId("delete"))

    pairs = []
    for event in audit.events.values():
        record = json.loads(event.encode())
        pairs.append((record["before_version"], record["after_version"]))
        assert profile.claims[0].text not in event.encode().decode()
    assert pairs == [(None, "v1"), ("v1", "v2"), ("v2", None)]


def test_pending_pre_upgrade_audit_event_replays_original_payload(foundation, principal, monkeypatch):
    store, ledger, audit, _ = foundation
    profile = synthetic_profile()
    operation_id = OperationId("legacy-create")
    audit.fail_once = True

    # Simulate the older app reaching the collector before receiving its reply.
    with monkeypatch.context() as legacy:
        legacy.setattr("app.foundation.storage.AuditEvent", lambda *args, **unused: AuditEvent(*args))
        with pytest.raises(AppError, match="unavailable"):
            store.confirm_profile(principal, profile, expected_version=None, operation_id=operation_id)
    original_receipt = audit.events[operation_id].encode()
    assert "before_version" not in json.loads(original_receipt)

    reopened = Store(store.volume, audit, ledger)
    assert reopened.confirm_profile(principal, profile, expected_version=None, operation_id=operation_id) == profile
    assert reopened.confirmed_profile(principal, profile.profile_id) == profile
    assert audit.events[operation_id].encode() == original_receipt
