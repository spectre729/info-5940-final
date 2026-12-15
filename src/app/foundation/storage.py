"""SQLite repositories guarded by authenticated ownership and audit receipts."""

import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from threading import RLock
from typing import Callable, Iterator, Protocol

from app.contracts.types import (
    AppError,
    ClaimId,
    ConfirmedClaim,
    ErrorCode,
    Evidence,
    EvidenceId,
    ListingDecision,
    ListingId,
    OperationId,
    Principal,
    ProfileId,
    ProfileVersion,
    UserStatus,
    VersionId,
)

from .access import PrivateVolume
from .audit import AuditEvent, AuditSink

SCHEMA_VERSION = 3
SUPPORTED_SNAPSHOT_VERSIONS = frozenset((1, 2, SCHEMA_VERSION))


class DeletionStore(Protocol):
    def contains(self, principal: Principal, profile_id: ProfileId) -> bool: ...

    def record(self, principal: Principal, profile_id: ProfileId) -> None: ...


@contextmanager
def connect(path: Path, *, write: bool = True) -> Iterator[sqlite3.Connection]:
    mode = "rw" if write else "ro"
    try:
        db = sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=2)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            if write:
                db.execute("PRAGMA secure_delete = ON")
            with db:
                yield db
        finally:
            db.close()
    except sqlite3.Error:
        raise AppError(ErrorCode.UNAVAILABLE) from None


def create_database(path: Path) -> None:
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
        os.close(fd)
    except OSError:
        raise AppError(ErrorCode.UNAVAILABLE) from None


class Store:
    def __init__(
        self, volume: PrivateVolume, audit: AuditSink, deletions: DeletionStore, *, initialize: bool = False,
    ):
        self.volume = volume
        self.audit = audit
        self.deletions = deletions
        self.database = volume.root / "app.sqlite3"
        self._lock = RLock()
        volume.check()
        if initialize:
            create_database(self.database)
        migrations = Path(__file__).with_name("migrations")
        with self._connect() as db:
            (version,) = db.execute("PRAGMA user_version").fetchone()
            if version == 0 and initialize:
                db.execute("PRAGMA journal_mode = WAL")
                db.executescript(
                    "\n".join((
                        "BEGIN IMMEDIATE;", (migrations / "001_initial.sql").read_text(),
                        (migrations / "002_delivery.sql").read_text(),
                        (migrations / "003_bullets.sql").read_text(), "COMMIT;",
                    ))
                )
                # Fresh database only. Existing stores use the backup-gated upgrade below.
                self._install_discovery(db)
            if db.execute("PRAGMA user_version").fetchone()[0] not in SUPPORTED_SNAPSHOT_VERSIONS:
                raise AppError(ErrorCode.UNAVAILABLE)

    @staticmethod
    def _install_discovery(db: sqlite3.Connection) -> None:
        migration = Path(__file__).with_name("migrations") / "discovery_v1.sql"
        db.executescript("\n".join(("BEGIN IMMEDIATE;", migration.read_text(), "COMMIT;")))

    def upgrade_discovery_schema(self, ensure_verified_backup: Callable[[], None]) -> None:
        """Verify a backup before adding discovery to a delivery-ready store."""
        with self._lock, self._connect() as db:
            (version,) = db.execute("PRAGMA user_version").fetchone()
            if version < 2 or version not in SUPPORTED_SNAPSHOT_VERSIONS:
                raise AppError(ErrorCode.UNAVAILABLE)
            tables = db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name IN ('discovery_runs','discovery_keys','discovery_cache')"
            ).fetchall()
            if len(tables) == 3:
                return
            if tables:
                raise AppError(ErrorCode.UNAVAILABLE)
            ensure_verified_backup()
            self._install_discovery(db)

    def upgrade_delivery_schema(self, ensure_verified_backup: Callable[[], None]) -> None:
        """Upgrade a v1 database only after its recovery service verifies a backup."""
        migration = Path(__file__).with_name("migrations") / "002_delivery.sql"
        with self._lock, self._connect() as db:
            (version,) = db.execute("PRAGMA user_version").fetchone()
            if version in (2, SCHEMA_VERSION):
                return
            if version != 1:
                raise AppError(ErrorCode.UNAVAILABLE)
            ensure_verified_backup()
            db.executescript("\n".join(("BEGIN IMMEDIATE;", migration.read_text(), "COMMIT;")))

    def upgrade_bullet_schema(self, ensure_verified_backup: Callable[[], None]) -> None:
        """Enable reviewed arrangements on a delivery-ready database."""
        migration = Path(__file__).with_name("migrations") / "003_bullets.sql"
        with self._lock, self._connect() as db:
            (version,) = db.execute("PRAGMA user_version").fetchone()
            if version == SCHEMA_VERSION:
                return
            if version != 2:
                raise AppError(ErrorCode.UNAVAILABLE)
            ensure_verified_backup()
            db.executescript("\n".join(("BEGIN IMMEDIATE;", migration.read_text(), "COMMIT;")))

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.volume.check()
        if self.database.is_symlink():
            raise AppError(ErrorCode.UNAVAILABLE)
        with connect(self.database) as db:
            yield db

    def _profile_row(
        self, db: sqlite3.Connection, principal: Principal, profile_id: ProfileId,
    ) -> tuple[str, str] | None:
        row = db.execute(
            "SELECT owner, version, snapshot FROM profiles WHERE id = ?", (profile_id,),
        ).fetchone()
        if row is not None and row[0] != principal.id:
            raise AppError(ErrorCode.FORBIDDEN)
        if self.deletions.contains(principal, profile_id):
            raise AppError(ErrorCode.NOT_FOUND)
        return None if row is None else (row[1], row[2])

    def confirmed_profile(self, principal: Principal, profile_id: ProfileId) -> ProfileVersion:
        with self._lock, self._connect() as db:
            row = self._profile_row(db, principal, profile_id)
            if row is None:
                raise AppError(ErrorCode.NOT_FOUND)
            return _decode_profile(row[1])

    def active_profile_id(self, principal: Principal) -> ProfileId | None:
        """Find the local user's current profile after reopening the store."""
        with self._lock, self._connect() as db:
            for (value,) in db.execute(
                "SELECT id FROM profiles WHERE owner = ? ORDER BY rowid DESC", (principal.id,),
            ):
                profile_id = ProfileId(value)
                if not self.deletions.contains(principal, profile_id):
                    return profile_id
        return None

    @contextmanager
    def profile_transaction(
        self, principal: Principal, profile_id: ProfileId,
    ) -> Iterator[tuple[sqlite3.Connection, VersionId]]:
        """Open one owned-profile transaction for an app repository."""
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self.require_profile(db, principal, profile_id)
            yield db, VersionId(row[0])

    def require_profile(
        self, db: sqlite3.Connection, principal: Principal, profile_id: ProfileId,
    ) -> tuple[str, str]:
        row = self._profile_row(db, principal, profile_id)
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND)
        return row

    def confirm_profile(
        self, principal: Principal, profile: ProfileVersion, *,
        expected_version: VersionId | None, operation_id: OperationId,
    ) -> ProfileVersion:
        data = _encode_profile(profile)
        _validate_profile(profile, data)
        event = AuditEvent(
            operation_id, principal.id, "confirm_profile", profile.profile_id, profile.id,
            before_version=expected_version, after_version=profile.id,
        )

        def check(db: sqlite3.Connection) -> None:
            row = self._profile_row(db, principal, profile.profile_id)
            if (None if row is None else row[0]) != expected_version or profile.id == expected_version:
                raise AppError(ErrorCode.CONFLICT, operation_id)

        def apply(db: sqlite3.Connection) -> None:
            db.execute(
                "INSERT INTO profiles(id, owner, version, snapshot) VALUES(?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET version = excluded.version, snapshot = excluded.snapshot",
                (profile.profile_id, principal.id, profile.id, data),
            )

        with self._lock:
            if self.deletions.contains(principal, profile.profile_id):
                raise AppError(ErrorCode.NOT_FOUND)
            self.audited_mutation(event, (expected_version, data), check, apply)
        return profile

    def delete_profile(
        self, principal: Principal, profile_id: ProfileId, *,
        expected_version: VersionId, operation_id: OperationId,
    ) -> None:
        event = AuditEvent(
            operation_id, principal.id, "delete_profile", profile_id, expected_version,
            before_version=expected_version,
        )

        def check(db: sqlite3.Connection) -> None:
            row = db.execute("SELECT owner, version FROM profiles WHERE id = ?", (profile_id,)).fetchone()
            if row is None:
                raise AppError(ErrorCode.NOT_FOUND)
            if row[0] != principal.id:
                raise AppError(ErrorCode.FORBIDDEN)
            if row[1] != expected_version:
                raise AppError(ErrorCode.CONFLICT, operation_id)

        def apply(db: sqlite3.Connection) -> None:
            self.deletions.record(principal, profile_id)
            db.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            # A failed request may be replayed by operation ID. Profile-specific
            # mutation fingerprints are no longer needed after deletion.
            db.execute(
                "DELETE FROM audit_outbox WHERE operation_id <> ? AND "
                "json_extract(CAST(event AS TEXT), '$.object_id') = ?",
                (operation_id, profile_id),
            )

        self.audited_mutation(event, (), check, apply)

    def listing_decision(
        self, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
    ) -> ListingDecision:
        with self._lock, self._connect() as db:
            row = self._decision_row(db, principal, profile_id, listing_id)
            if row is None:
                raise AppError(ErrorCode.NOT_FOUND)
            return ListingDecision(listing_id, UserStatus(row[0]), row[1], profile_id)

    def _decision_row(
        self, db: sqlite3.Connection, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
    ) -> tuple[str, int] | None:
        if self._profile_row(db, principal, profile_id) is None:
            raise AppError(ErrorCode.NOT_FOUND)
        return db.execute(
            "SELECT status, revision FROM listing_decisions WHERE profile_id = ? AND listing_id = ?",
            (profile_id, listing_id),
        ).fetchone()

    def set_status(
        self, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
        status: UserStatus, *, expected_revision: int, operation_id: OperationId,
    ) -> ListingDecision:
        if (
            not isinstance(status, UserStatus)
            or type(expected_revision) is not int
            or not 0 <= expected_revision < 2**63 - 1
            or not isinstance(listing_id, str)
            or not 1 <= len(listing_id) <= 96
        ):
            raise AppError(ErrorCode.VALIDATION)
        event = AuditEvent(operation_id, principal.id, "set_listing_status", profile_id, str(expected_revision))
        decision = ListingDecision(listing_id, status, expected_revision + 1, profile_id)

        def check(db: sqlite3.Connection) -> None:
            row = self._decision_row(db, principal, profile_id, listing_id)
            if (0 if row is None else row[1]) != expected_revision:
                raise AppError(ErrorCode.CONFLICT, operation_id)

        def apply(db: sqlite3.Connection) -> None:
            db.execute(
                "INSERT INTO listing_decisions VALUES (?, ?, ?, ?) ON CONFLICT(profile_id, listing_id)"
                " DO UPDATE SET status = excluded.status, revision = excluded.revision",
                (profile_id, listing_id, status, decision.revision),
            )

        with self._lock:
            if self.deletions.contains(principal, profile_id):
                raise AppError(ErrorCode.NOT_FOUND)
            self.audited_mutation(event, (listing_id, status), check, apply)
        return decision

    def audited_mutation(
        self, event: AuditEvent, payload: tuple, check: Callable[[sqlite3.Connection], None],
        apply: Callable[[sqlite3.Connection], None],
    ) -> None:
        event_bytes = event.encode()
        fingerprint = sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()
        with self._lock:
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute(
                    "SELECT event, fingerprint, committed FROM audit_outbox WHERE operation_id = ?",
                    (event.operation_id,),
                ).fetchone()
                if row is not None:
                    if row[1] != fingerprint:
                        raise AppError(ErrorCode.CONFLICT, event.operation_id)
                    if row[0] != event_bytes:
                        # Pending operations may have reached the collector before the
                        # version pair was added. Replay the original receipt payload.
                        legacy = replace(event, before_version=None, after_version=None)
                        if row[0] != legacy.encode():
                            raise AppError(ErrorCode.CONFLICT, event.operation_id)
                        event = legacy
                    if row[2]:
                        return
                check(db)
                db.execute(
                    "INSERT OR IGNORE INTO audit_outbox(operation_id,event,fingerprint) VALUES (?, ?, ?)",
                    (event.operation_id, event_bytes, fingerprint),
                )
            # The collector may already have accepted this ID if a reply was lost.
            self.audit.append(event)
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                check(db)
                apply(db)
                db.execute("UPDATE audit_outbox SET committed = 1 WHERE operation_id = ?", (event.operation_id,))

    def snapshot_database(self, destination: Path) -> None:
        with self._lock, self._connect() as source, connect(destination) as target:
            source.backup(target, pages=64)


def _encode_profile(profile: ProfileVersion) -> str:
    # B1 fingerprints the exact JSON for pending operations. Keep legacy bytes
    # when a claim has no B2 metadata, including during receipt reconciliation.
    snapshot = asdict(profile)
    for claim in snapshot["claims"]:
        if claim["fact_key"] is None:
            del claim["fact_key"]
        if claim["is_resume_bullet"] is False:
            del claim["is_resume_bullet"]
    return json.dumps(snapshot, separators=(",", ":"), sort_keys=True)


def _validate_profile(profile: ProfileVersion, data: str) -> None:
    claim_ids = {claim.id for claim in profile.claims}
    if (
        len(data.encode()) > 1_048_576
        or len(claim_ids) != len(profile.claims)
        or any(not claim.id or not claim.text.strip() or not claim.evidence for claim in profile.claims)
        or any(type(c.is_resume_bullet) is not bool for c in profile.claims)
        or any(c.fact_key is not None and (
            not isinstance(c.fact_key, str) or not c.fact_key.strip() or len(c.fact_key) > 100
        ) for c in profile.claims)
        or any(not e.id or not e.source_ref.strip() or not e.excerpt.strip() for c in profile.claims for e in c.evidence)
    ):
        raise AppError(ErrorCode.VALIDATION)


def _decode_profile(data: str) -> ProfileVersion:
    profile = json.loads(data)
    claims = tuple(
        ConfirmedClaim(
            ClaimId(claim["id"]), claim["text"],
            tuple(Evidence(EvidenceId(e["id"]), e["source_ref"], e["excerpt"]) for e in claim["evidence"]),
            fact_key=claim.get("fact_key"),
            is_resume_bullet=claim.get("is_resume_bullet", False),
        )
        for claim in profile["claims"]
    )
    return ProfileVersion(
        ProfileId(profile["profile_id"]), VersionId(profile["id"]), claims,
        tuple(tuple(pair) for pair in profile["preferences"]),
    )
