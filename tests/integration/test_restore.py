from datetime import UTC, datetime, timedelta
from shutil import copyfile

import pytest

from app.contracts.types import AppError, ListingId, OperationId, UserStatus
from app.foundation.recovery import BackupManager, DeletionLedger
from app.foundation.storage import Store, connect

from test_foundation_restart import foundation, principal, synthetic_profile  # noqa: F401


def test_restore_of_exact_backup_replays_post_snapshot_delete(foundation, principal):
    store, ledger, audit, open_volume = foundation
    keep, delete = synthetic_profile("keep"), synthetic_profile("delete")
    store.confirm_profile(principal, keep, expected_version=None, operation_id=OperationId("keep"))
    store.confirm_profile(principal, delete, expected_version=None, operation_id=OperationId("remove"))
    for status in (UserStatus.SAVED, UserStatus.HIDDEN):
        store.set_status(
            principal, keep.profile_id, ListingId(status.value), status,
            expected_revision=0, operation_id=OperationId(status.value),
        )
    manager = BackupManager(ledger, b"k" * 32)
    backup_time = datetime(2026, 12, 13, 12, tzinfo=UTC)
    manifest = manager.backup(store, now=backup_time)
    archived_db = ledger.volume.root / manifest.id / "app.sqlite3"
    with connect(archived_db, write=False) as db:
        assert {row[0] for row in db.execute("SELECT id FROM profiles")} == {keep.profile_id, delete.profile_id}
    assert not manager.is_due(manifest, backup_time + timedelta(hours=11))
    assert manager.is_due(manifest, backup_time + timedelta(hours=12))
    store.delete_profile(principal, delete.profile_id, expected_version=delete.id, operation_id=OperationId("delete"))

    destination = open_volume("clean")
    manager.restore(manifest.id, destination)
    restored = Store(destination, audit, ledger)
    assert restored.confirmed_profile(principal, keep.profile_id) == keep
    for status in (UserStatus.SAVED, UserStatus.HIDDEN):
        assert restored.listing_decision(principal, keep.profile_id, ListingId(status.value)).status == status
    with pytest.raises(AppError, match="not_found"):
        restored.confirmed_profile(principal, delete.profile_id)
    with connect(restored.database, write=False) as db:
        assert db.execute("SELECT id FROM profiles").fetchall() == [(keep.profile_id,)]


def test_restore_rejects_wrong_key_corruption_and_unrelated_ledger(foundation, principal):
    store, ledger, _, open_volume = foundation
    profile = synthetic_profile()
    store.confirm_profile(principal, profile, expected_version=None, operation_id=OperationId("profile"))
    manager = BackupManager(ledger, b"k" * 32)
    manifest = manager.backup(store)
    destination = open_volume("clean")
    with pytest.raises(AppError, match="unavailable"):
        BackupManager(ledger, b"z" * 32).restore(manifest.id, destination)
    ledger.path.rename(ledger.path.with_name("old-ledger.sqlite3"))
    unrelated = DeletionLedger(ledger.volume, open_volume("unrelated-checkpoint"), initialize=True)
    with pytest.raises(AppError, match="unavailable"):
        BackupManager(unrelated, b"k" * 32).restore(manifest.id, destination)
    with (ledger.volume.root / manifest.id / "app.sqlite3").open("ab") as file:
        file.write(b"test modification")
    with pytest.raises(AppError, match="unavailable"):
        manager.restore(manifest.id, destination)
    assert not (destination.root / "app.sqlite3").exists()


def test_restore_leaves_existing_working_database_in_place(foundation):
    store, ledger, audit, open_volume = foundation
    manager = BackupManager(ledger, b"k" * 32)
    manifest = manager.backup(store)
    destination = Store(open_volume("clean"), audit, ledger, initialize=True)
    before = destination.database.stat().st_ino
    with pytest.raises(AppError, match="unavailable"):
        manager.restore(manifest.id, destination.volume)
    assert destination.database.stat().st_ino == before


def test_restore_rejects_old_copy_of_same_ledger_even_when_backup_generation_matches(foundation, principal):
    store, ledger, _, open_volume = foundation
    profile = synthetic_profile()
    store.confirm_profile(principal, profile, expected_version=None, operation_id=OperationId("create"))
    manager = BackupManager(ledger, b"k" * 32)
    manifest = manager.backup(store)
    stale_copy = ledger.volume.root / "stale.sqlite3"
    copyfile(ledger.path, stale_copy)

    store.delete_profile(principal, profile.profile_id, expected_version=profile.id, operation_id=OperationId("delete"))
    assert ledger.snapshot()[:2] == (manifest.ledger_id, manifest.deletion_generation + 1)
    stale_copy.replace(ledger.path)
    with connect(ledger.path, write=False) as old:
        assert old.execute("SELECT id FROM ledger").fetchone() == (manifest.ledger_id,)
        assert old.execute("SELECT COALESCE(MAX(generation), 0) FROM deletions").fetchone() == (
            manifest.deletion_generation,
        )

    destination = open_volume("clean")
    with pytest.raises(AppError, match="unavailable"):
        manager.restore(manifest.id, destination)
    assert not (destination.root / "app.sqlite3").exists()
    with pytest.raises(AppError, match="unavailable"):
        DeletionLedger(ledger.volume, ledger.checkpoint_volume)


def test_restore_requires_checkpoint_outside_backup_and_working_store(foundation):
    store, ledger, _, _ = foundation
    manager = BackupManager(ledger, b"k" * 32)
    manifest = manager.backup(store)
    with pytest.raises(AppError, match="unavailable"):
        manager.restore(manifest.id, ledger.checkpoint_volume)
    ledger.checkpoint_path.rename(ledger.checkpoint_path.with_name("missing-checkpoint.sqlite3"))
    with pytest.raises(AppError, match="unavailable"):
        DeletionLedger(ledger.volume, ledger.checkpoint_volume)
