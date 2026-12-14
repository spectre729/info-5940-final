"""Persist scan results before optional, consent-based email delivery."""

import json
import sqlite3
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import StrEnum
from threading import Lock
from urllib.parse import urlsplit
from uuid import uuid4

from app.contracts.types import (
    AppError, ErrorCode, ListingId, OperationId, Principal, ProfileId, ScanId, VersionId,
)
from app.foundation.audit import AuditEvent
from app.foundation.storage import Store

from .smtp import MailOutcome, MailTransport, validated_mailbox


class ScanStatus(StrEnum):
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"


class DeliveryStatus(StrEnum):
    NOT_ATTEMPTED = "not_attempted"
    SKIPPED = "skipped"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True, slots=True)
class DeliveryItem:
    listing_id: ListingId
    content_version: str
    title: str
    summary: str
    url: str | None = None
    stale: bool = False


MAX_RESULT_BYTES = 262_144


@dataclass(frozen=True, slots=True)
class ScanResult:
    run_id: ScanId
    profile_id: ProfileId
    profile_version: VersionId
    status: ScanStatus
    items: tuple[DeliveryItem, ...]

    def encoded_items(self) -> bytes:
        # Escape isolated surrogates so B3 can retain an unencodable result
        # locally and reject it before SMTP. Count valid text as UTF-8.
        payload = [asdict(item) for item in self.items]
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8", errors="backslashreplace",
        )


@dataclass(frozen=True, slots=True)
class DeliverySettings:
    revision: int = 0
    recipient: str | None = None
    enabled: bool = False


@dataclass(frozen=True, slots=True)
class DeliveryAttempt:
    run_id: ScanId
    status: DeliveryStatus
    attempt_id: OperationId | None = None
    consent_revision: int = 0


class DeliveryService:
    """Bind one instance at startup. The scan coordinator supplies completed results."""

    def __init__(self, store: Store, transport: MailTransport | None = None):
        self._store = store
        self._transport = transport
        self._email_lock = Lock()

    @property
    def relay_configured(self) -> bool:
        return self._transport is not None

    def save_result(
        self, principal: Principal, result: ScanResult, *,
        on_insert: Callable[[sqlite3.Connection, VersionId], None] | None = None,
    ) -> None:
        """Publish a new result and its optional local scan records atomically."""
        _validate_result(result)
        encoded = result.encoded_items()
        if len(encoded) > MAX_RESULT_BYTES:
            raise AppError(ErrorCode.VALIDATION)
        record = (result.profile_id, result.profile_version, result.status, encoded.decode("utf-8"))
        with self._store.profile_transaction(principal, result.profile_id) as (db, current_version):
            existing = db.execute(
                "SELECT profile_id, profile_version, status, items FROM scan_results WHERE run_id = ?",
                (result.run_id,),
            ).fetchone()
            if existing is None:
                db.execute("INSERT INTO scan_results VALUES (?, ?, ?, ?, ?)", (result.run_id, *record))
                if on_insert is not None:
                    on_insert(db, current_version)
            elif existing[:3] != record[:3]:
                raise AppError(ErrorCode.CONFLICT)
            else:
                try:
                    stored = json.loads(existing[3])
                except (ValueError, TypeError, RecursionError):
                    raise AppError(ErrorCode.UNAVAILABLE) from None
                if stored != [asdict(item) for item in result.items]:
                    raise AppError(ErrorCode.CONFLICT)

    def in_app_result(self, principal: Principal, profile_id: ProfileId, run_id: ScanId) -> ScanResult:
        with self._store.profile_transaction(principal, profile_id) as (db, _):
            return _read_result(db, profile_id, run_id)

    def settings(self, principal: Principal, profile_id: ProfileId) -> DeliverySettings:
        with self._store.profile_transaction(principal, profile_id) as (db, _):
            return _read_settings(db, profile_id)

    def configure_delivery(
        self, principal: Principal, profile_id: ProfileId, *, recipient: str | None, enabled: bool,
        expected_revision: int, operation_id: OperationId,
    ) -> DeliverySettings:
        try:
            address = validated_mailbox(recipient) if recipient is not None else None
        except ValueError:
            raise AppError(ErrorCode.VALIDATION, operation_id) from None
        if (
            type(enabled) is not bool or (enabled and address is None)
            or type(expected_revision) is not int or not 0 <= expected_revision < 2**63 - 1
        ):
            raise AppError(ErrorCode.VALIDATION, operation_id)
        new = DeliverySettings(expected_revision + 1, address, enabled)
        event = AuditEvent(
            operation_id, principal.id, "configure_delivery", profile_id, str(new.revision),
            before_version=str(expected_revision), after_version=str(new.revision),
        )

        def check(db: sqlite3.Connection) -> None:
            self._store.require_profile(db, principal, profile_id)
            if _read_settings(db, profile_id).revision != expected_revision:
                raise AppError(ErrorCode.CONFLICT, operation_id)

        def apply(db: sqlite3.Connection) -> None:
            db.execute(
                "INSERT INTO delivery_settings VALUES (?, ?, ?, ?) "
                "ON CONFLICT(profile_id) DO UPDATE SET revision = excluded.revision,"
                " recipient = excluded.recipient, enabled = excluded.enabled",
                (profile_id, new.revision, new.recipient, new.enabled),
            )

        with self._email_lock:
            self._store.confirmed_profile(principal, profile_id)
            self._store.audited_mutation(event, (address, enabled), check, apply)
        return new

    def attempt(self, principal: Principal, profile_id: ProfileId, run_id: ScanId) -> DeliveryAttempt:
        with self._store.profile_transaction(principal, profile_id) as (db, _):
            _read_result(db, profile_id, run_id)
            return _read_attempt(db, run_id)

    def recover_interrupted(self, principal: Principal, profile_id: ProfileId) -> None:
        """Call once at startup before dispatching any new email work."""
        with self._email_lock, self._store.profile_transaction(principal, profile_id) as (db, _):
            db.execute(
                "UPDATE delivery_attempts SET status = 'uncertain', changed_at = CURRENT_TIMESTAMP"
                " WHERE status = 'sending' AND run_id IN (SELECT run_id FROM scan_results WHERE profile_id = ?)",
                (profile_id,),
            )

    def deliver(self, principal: Principal, profile_id: ProfileId, run_id: ScanId) -> DeliveryAttempt:
        # Serialize send and consent changes in the app, without an open DB
        # transaction during the audit or SMTP calls.
        with self._email_lock:
            with self._store.profile_transaction(principal, profile_id) as (db, current_version):
                result = _read_result(db, profile_id, run_id)
                attempt = _read_attempt(db, run_id)
                if attempt.status != DeliveryStatus.NOT_ATTEMPTED:
                    return attempt
                consent = _read_settings(db, profile_id)
                eligible = (
                    _eligible_items(db, result, consent.recipient)
                    if consent.enabled and consent.recipient
                    and result.profile_version == current_version and result.status != ScanStatus.FAILED
                    else ()
                )
                if not eligible:
                    status = DeliveryStatus.SKIPPED
                elif self._transport is None:
                    status = DeliveryStatus.FAILED
                else:
                    status = DeliveryStatus.SENDING
                attempt_id = OperationId(uuid4().hex)
                db.execute(
                    "INSERT INTO delivery_attempts(run_id,attempt_id,consent_revision,recipient,status)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (run_id, attempt_id, consent.revision, consent.recipient if eligible else None, status),
                )
                db.executemany(
                    "INSERT INTO delivery_attempt_items VALUES (?, ?, ?)",
                    [(run_id, item.listing_id, item.content_version) for item in eligible],
                )
            if status != DeliveryStatus.SENDING:
                return DeliveryAttempt(run_id, status, attempt_id, consent.revision)

            event = AuditEvent(attempt_id, principal.id, "send_delivery", run_id, str(consent.revision))
            try:
                self._store.audit.append(event)
            except AppError:
                outcome = MailOutcome.FAILED
            else:
                with self._store.profile_transaction(principal, profile_id) as (db, current_version):
                    currently_allowed = (
                        _read_settings(db, profile_id) == consent
                        and result.profile_version == current_version
                    )
                if not currently_allowed:
                    outcome = MailOutcome.FAILED
                else:
                    assert self._transport is not None and consent.recipient is not None
                    try:
                        outcome = self._transport.send(
                            consent.recipient, "Job Agent scan results", _digest_body(eligible, result.status),
                        )
                    except OSError:
                        outcome = MailOutcome.UNCERTAIN

            finished = DeliveryStatus(outcome)
            with self._store.profile_transaction(principal, profile_id) as (db, _):
                db.execute(
                    "UPDATE delivery_attempts SET status = ?, changed_at = CURRENT_TIMESTAMP"
                    " WHERE run_id = ? AND status = 'sending'",
                    (finished, run_id),
                )
                return _read_attempt(db, run_id)


def _read_settings(db: sqlite3.Connection, profile_id: ProfileId) -> DeliverySettings:
    row = db.execute(
        "SELECT revision, recipient, enabled FROM delivery_settings WHERE profile_id = ?", (profile_id,),
    ).fetchone()
    return DeliverySettings() if row is None else DeliverySettings(row[0], row[1], bool(row[2]))


def _read_result(db: sqlite3.Connection, profile_id: ProfileId, run_id: ScanId) -> ScanResult:
    row = db.execute(
        "SELECT profile_version, status, items FROM scan_results WHERE profile_id = ? AND run_id = ?",
        (profile_id, run_id),
    ).fetchone()
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND)
    return ScanResult(
        run_id, profile_id, VersionId(row[0]), ScanStatus(row[1]),
        tuple(DeliveryItem(**item) for item in json.loads(row[2])),
    )


def _read_attempt(db: sqlite3.Connection, run_id: ScanId) -> DeliveryAttempt:
    row = db.execute(
        "SELECT status, attempt_id, consent_revision FROM delivery_attempts WHERE run_id = ?", (run_id,),
    ).fetchone()
    return (
        DeliveryAttempt(run_id, DeliveryStatus.NOT_ATTEMPTED)
        if row is None else DeliveryAttempt(run_id, DeliveryStatus(row[0]), OperationId(row[1]), row[2])
    )


def _eligible_items(
    db: sqlite3.Connection, result: ScanResult, recipient: str,
) -> tuple[DeliveryItem, ...]:
    return tuple(
        item for item in result.items
        if not item.stale and db.execute(
            "SELECT 1 FROM delivery_attempt_items AS i"
            " JOIN delivery_attempts AS a USING(run_id) JOIN scan_results AS r USING(run_id)"
            " WHERE r.profile_id = ? AND a.recipient = ? AND i.listing_id = ? AND i.content_version = ?"
            " AND a.status IN ('sending', 'sent', 'uncertain') LIMIT 1",
            (result.profile_id, recipient, item.listing_id, item.content_version),
        ).fetchone() is None
    )


def _digest_body(items: tuple[DeliveryItem, ...], status: ScanStatus) -> str:
    heading = "Some job sources were unavailable.\n\n" if status == ScanStatus.PARTIAL else ""
    return heading + "\n\n".join(
        "\n".join(part for part in (item.title, item.summary, item.url) if part) for item in items
    )


def _validate_result(result: ScanResult) -> None:
    if (
        not isinstance(result.status, ScanStatus) or not isinstance(result.items, tuple)
        or len(result.items) > 100 or not isinstance(result.run_id, str)
        or not 1 <= len(result.run_id) <= 96
        or any(not (ch.isascii() and (ch.isalnum() or ch in "_-")) for ch in result.run_id)
    ):
        raise AppError(ErrorCode.VALIDATION)
    seen = set()
    for item in result.items:
        if (
            not isinstance(item, DeliveryItem) or type(item.stale) is not bool
            or any(not isinstance(value, str) or not value.strip() or len(value) > limit for value, limit in (
                (item.listing_id, 96), (item.content_version, 96), (item.title, 300), (item.summary, 2000),
            ))
            or item.listing_id in seen
        ):
            raise AppError(ErrorCode.VALIDATION)
        if item.url is not None:
            try:
                if not isinstance(item.url, str) or len(item.url) > 2048 or any(ch.isspace() for ch in item.url):
                    raise ValueError
                link = urlsplit(item.url)
                if link.scheme not in ("https", "http") or not link.hostname or link.username is not None:
                    raise ValueError
            except ValueError:
                raise AppError(ErrorCode.VALIDATION) from None
        seen.add(item.listing_id)
