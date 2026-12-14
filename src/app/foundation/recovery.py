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
from .storage import Store, connect, create_database


class DeletionLedger:
    """Monotonic deletion state on the independent recovery volume."""

    def __init__(self, volume: PrivateVolume, *, initialize: bool = False):
        self.volume = volume
        self.path = volume.root / "deletions.sqlite3"
        volume.check()
        if initialize:
            create_database(self.path)
            with connect(self.path) as db:
                db.execute("CREATE TABLE ledger(id TEXT NOT NULL)")
                db.execute("INSERT INTO ledger VALUES (?)", (uuid4().hex,))
                db.execute(
                    "CREATE TABLE deletions(generation INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " owner TEXT NOT NULL, profile_id TEXT NOT NULL, UNIQUE(owner, profile_id))"
                )
        self.snapshot()

    def record(self, principal: Principal, profile_id: ProfileId) -> None:
        self.volume.check()
        with connect(self.path) as db:
            db.execute(
                "INSERT OR IGNORE INTO deletions(owner, profile_id) VALUES (?, ?)",
                (principal.id, profile_id),
            )

    def contains(self, principal: Principal, profile_id: ProfileId) -> bool:
        self.volume.check()
        with connect(self.path, write=False) as db:
            return db.execute(
                "SELECT 1 FROM deletions WHERE owner = ? AND profile_id = ?", (principal.id, profile_id),
            ).fetchone() is not None

    def snapshot(self) -> tuple[str, int, list[tuple[str, str]]]:
        self.volume.check()
        with connect(self.path, write=False) as db:
            db.execute("BEGIN")
            identities = db.execute("SELECT id FROM ledger").fetchall()
            if len(identities) != 1:
                raise AppError(ErrorCode.UNAVAILABLE)
            rows = db.execute("SELECT generation, owner, profile_id FROM deletions ORDER BY generation").fetchall()
            return identities[0][0], rows[-1][0] if rows else 0, [(row[1], row[2]) for row in rows]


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

    def backup(self, store: Store, *, now: datetime | None = None) -> BackupManifest:
        volume = self.ledger.volume
        _require_independent(store.volume, volume)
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
        """Publish an intact database only after applying later deletions.

        The caller must stop private writes during recovery and open the restored
        store only after this returns. Existing database files cannot be replaced.
        """
        _require_independent(destination, self.ledger.volume)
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
                    # A snapshot may use WAL mode. Publish one self-contained file.
                with connect(staged) as db:
                    db.execute("PRAGMA journal_mode = DELETE")
                _verify_database(staged)
                _sync(staged)
                destination.check()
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
            or db.execute("PRAGMA user_version").fetchone() != (1,)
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
