"""Consistent snapshots and deletion-aware restore into a clean encrypted store."""

import hmac
import json
import os
import shutil
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from app.contracts.types import AppError, ErrorCode, Principal, ProfileId

from .access import PrivateVolume
from .storage import SUPPORTED_SNAPSHOT_VERSIONS, Store, connect, create_database


class DeletionLedger:
    """Deletion history and a checkpoint outside the volume holding its copies."""

    def __init__(
        self, volume: PrivateVolume, checkpoint_volume: PrivateVolume, *, initialize: bool = False,
    ):
        self.volume = volume
        self.checkpoint_volume = checkpoint_volume
        self.path = volume.root / "deletions.sqlite3"
        self.checkpoint_path = checkpoint_volume.root / "deletion-checkpoint.sqlite3"
        _require_independent(volume, checkpoint_volume)
        if initialize:
            if any(path.exists() or path.is_symlink() for path in (self.path, self.checkpoint_path)):
                raise AppError(ErrorCode.UNAVAILABLE)
            ledger_id = uuid4().hex
            create_database(self.path)
            with connect(self.path) as db:
                db.execute("CREATE TABLE ledger(id TEXT NOT NULL)")
                db.execute("INSERT INTO ledger VALUES (?)", (ledger_id,))
                db.execute(
                    "CREATE TABLE deletions(generation INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " owner TEXT NOT NULL, profile_id TEXT NOT NULL, UNIQUE(owner, profile_id))"
                )
            create_database(self.checkpoint_path)
            with connect(self.checkpoint_path) as db:
                db.execute(
                    "CREATE TABLE checkpoint(ledger_id TEXT PRIMARY KEY, generation INTEGER NOT NULL)"
                )
                db.execute("INSERT INTO checkpoint VALUES (?, 0)", (ledger_id,))
            _sync(volume.root)
            _sync(checkpoint_volume.root)
        self.snapshot()

    def record(self, principal: Principal, profile_id: ProfileId) -> None:
        self._check_storage()
        with connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            ledger_id, generation = self._verified_position(db)
            existing = db.execute(
                "SELECT 1 FROM deletions WHERE owner = ? AND profile_id = ?", (principal.id, profile_id),
            ).fetchone()
            if existing is not None:
                return
            (next_generation,) = db.execute(
                "INSERT INTO deletions(owner, profile_id) VALUES (?, ?) RETURNING generation",
                (principal.id, profile_id),
            ).fetchone()
            # Advance the independent checkpoint first. If the ledger commit then
            # fails, the mismatch blocks recovery until deletion state is verified.
            with connect(self.checkpoint_path) as checkpoint:
                updated = checkpoint.execute(
                    "UPDATE checkpoint SET generation = ? WHERE ledger_id = ? AND generation = ?",
                    (next_generation, ledger_id, generation),
                )
                if updated.rowcount != 1:
                    raise AppError(ErrorCode.UNAVAILABLE)

    def contains(self, principal: Principal, profile_id: ProfileId) -> bool:
        self._check_storage()
        with connect(self.path, write=False) as db:
            db.execute("BEGIN")
            self._verified_position(db)
            return db.execute(
                "SELECT 1 FROM deletions WHERE owner = ? AND profile_id = ?", (principal.id, profile_id),
            ).fetchone() is not None

    def snapshot(self) -> tuple[str, int, list[tuple[str, str]]]:
        self._check_storage()
        with connect(self.path, write=False) as db:
            db.execute("BEGIN")
            ledger_id, generation = self._verified_position(db)
            deleted = db.execute("SELECT owner, profile_id FROM deletions ORDER BY generation").fetchall()
            return ledger_id, generation, deleted

    def _check_storage(self) -> None:
        _require_independent(self.volume, self.checkpoint_volume)
        if self.path.is_symlink() or self.checkpoint_path.is_symlink():
            raise AppError(ErrorCode.UNAVAILABLE)

    def _verified_position(self, db: sqlite3.Connection) -> tuple[str, int]:
        identities = db.execute("SELECT id FROM ledger").fetchall()
        if len(identities) != 1:
            raise AppError(ErrorCode.UNAVAILABLE)
        (generation,) = db.execute("SELECT COALESCE(MAX(generation), 0) FROM deletions").fetchone()
        position = identities[0][0], generation
        with connect(self.checkpoint_path, write=False) as checkpoint:
            if checkpoint.execute("SELECT ledger_id, generation FROM checkpoint").fetchall() != [position]:
                raise AppError(ErrorCode.UNAVAILABLE)
        return position


@dataclass(frozen=True, slots=True)
class BackupManifest:
    id: str
    created_at: str
    ledger_id: str
    deletion_generation: int
    database_sha256: str


class BackupManager:
    def __init__(self, ledger: DeletionLedger, integrity_key: bytes):
        if len(integrity_key) < 32:
            raise AppError(ErrorCode.UNAVAILABLE)
        self._key = integrity_key
        self.ledger = ledger

    def upgrade_discovery_schema(self, store: Store) -> None:
        """Verify the pre-discovery snapshot before adding the B4 tables."""
        store.upgrade_discovery_schema(lambda: self.verify(self.backup(store).id))

    def upgrade_delivery_schema(self, store: Store) -> None:
        """Back up an existing v1 store before enabling its delivery tables."""
        def ensure_verified_backup() -> None:
            self.verify(self.backup(store).id)

        store.upgrade_delivery_schema(ensure_verified_backup)

    def upgrade_bullet_schema(self, store: Store) -> None:
        """Verify a recovery copy before enabling B5 on an existing B3 store."""
        store.upgrade_bullet_schema(lambda: self.verify(self.backup(store).id))

    def backup(self, store: Store, *, now: datetime | None = None) -> BackupManifest:
        volume = self.ledger.volume
        _require_independent(store.volume, volume)
        _require_independent(store.volume, self.ledger.checkpoint_volume)
        if store.deletions is not self.ledger:
            raise AppError(ErrorCode.UNAVAILABLE)
        captured_at = (now or datetime.now(UTC)).isoformat()
        ledger_id, generation, _ = self.ledger.snapshot()
        backup_id = uuid4().hex
        try:
            with TemporaryDirectory(prefix=".backup-", dir=volume.root) as temp:
                staged = Path(temp)
                database = staged / "app.sqlite3"
                create_database(database)
                store.snapshot_database(database)
                _verify_database(database)
                manifest = BackupManifest(backup_id, captured_at, ledger_id, generation, _checksum(database))
                encoded = json.dumps(asdict(manifest), sort_keys=True).encode()
                (staged / "manifest.json").write_bytes(encoded)
                (staged / "manifest.hmac").write_text(self._sign(encoded))
                for path in staged.iterdir():
                    _sync(path)
                _sync(staged)
                volume.check()
                staged.rename(volume.root / backup_id)
                _sync(volume.root)
                return manifest
        except OSError:
            raise AppError(ErrorCode.UNAVAILABLE) from None

    def verify(self, backup_id: str) -> BackupManifest:
        self.ledger.volume.check()
        try:
            if UUID(backup_id).hex != backup_id:
                raise ValueError
            root = self.ledger.volume.root / backup_id
            if root.resolve() != root:
                raise ValueError
            manifest = root / "manifest.json"
            tag = root / "manifest.hmac"
            database = root / "app.sqlite3"
            if any(path.is_symlink() or not path.is_file() for path in (manifest, tag, database)):
                raise ValueError
            with manifest.open("rb") as file:
                encoded = file.read(4096)
            with tag.open() as file:
                received = file.read(128)
            if not hmac.compare_digest(received, self._sign(encoded)):
                raise ValueError
            entry = BackupManifest(**json.loads(encoded))
            if entry.id != backup_id or not hmac.compare_digest(entry.database_sha256, _checksum(database)):
                raise ValueError
            _verify_database(database)
            return entry
        except (OSError, ValueError, TypeError):
            raise AppError(ErrorCode.UNAVAILABLE) from None

    def is_due(self, last_verified: BackupManifest | None, now: datetime) -> bool:
        return last_verified is None or now - datetime.fromisoformat(last_verified.created_at) >= timedelta(hours=12)

    def restore(self, backup_id: str, destination: PrivateVolume) -> BackupManifest:
        """Publish recovered data after applying later deletions and disabling email.

        The caller must stop private writes during recovery and open the restored
        store only after this returns. Existing database files cannot be replaced.
        """
        _require_independent(destination, self.ledger.volume)
        _require_independent(destination, self.ledger.checkpoint_volume)
        entry = self.verify(backup_id)
        ledger_id, generation, deleted = self.ledger.snapshot()
        if entry.ledger_id != ledger_id or entry.deletion_generation > generation:
            raise AppError(ErrorCode.UNAVAILABLE)
        source = self.ledger.volume.root / backup_id / "app.sqlite3"
        try:
            with TemporaryDirectory(prefix=".restore-", dir=destination.root) as temp:
                staged = Path(temp) / "app.sqlite3"
                create_database(staged)
                shutil.copyfile(source, staged)
                if not hmac.compare_digest(entry.database_sha256, _checksum(staged)):
                    raise AppError(ErrorCode.UNAVAILABLE)
                with connect(staged) as db:
                    db.executemany("DELETE FROM profiles WHERE owner = ? AND id = ?", deleted)
                    db.executemany(
                        "DELETE FROM audit_outbox WHERE json_extract(CAST(event AS TEXT), '$.actor_id') = ?"
                        " AND json_extract(CAST(event AS TEXT), '$.object_id') = ?",
                        deleted,
                    )
                    (version,) = db.execute("PRAGMA user_version").fetchone()
                    if version >= 2:
                        # A historical opt-in cannot authorize email after recovery.
                        db.execute("UPDATE delivery_settings SET enabled = 0 WHERE enabled = 1")
                    # A snapshot may use WAL mode. Publish one self-contained file.
                with connect(staged) as db:
                    db.execute("PRAGMA journal_mode = DELETE")
                _verify_database(staged)
                _sync(staged)
                destination.check()
                if self.ledger.snapshot() != (ledger_id, generation, deleted):
                    raise AppError(ErrorCode.UNAVAILABLE)
                published = destination.root / "app.sqlite3"
                os.link(staged, published)
                try:
                    _sync(destination.root)
                except OSError:
                    published.unlink()
                    raise
        except OSError:
            raise AppError(ErrorCode.UNAVAILABLE) from None
        return entry

    def _sign(self, data: bytes) -> str:
        return hmac.digest(self._key, data, "sha256").hex()


def _require_independent(primary: PrivateVolume, recovery: PrivateVolume) -> None:
    primary.check()
    recovery.check()
    if (
        primary.identity == recovery.identity
        or primary.root.is_relative_to(recovery.root)
        or recovery.root.is_relative_to(primary.root)
    ):
        raise AppError(ErrorCode.UNAVAILABLE)


def _verify_database(path: Path) -> None:
    with connect(path, write=False) as db:
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone() is not None
            or db.execute("PRAGMA user_version").fetchone()[0] not in SUPPORTED_SNAPSHOT_VERSIONS
        ):
            raise AppError(ErrorCode.UNAVAILABLE)


def _checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _sync(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
