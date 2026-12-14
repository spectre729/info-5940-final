import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from unittest.mock import Mock

import pytest

from app.contracts.types import AppError, ListingId, OperationId, Principal, PrincipalId, ScanId
from app.delivery.service import (
    DeliveryItem, DeliveryService, DeliveryStatus, ScanResult, ScanStatus,
)
from app.delivery.smtp import MailOutcome, SmtpTransport
from app.foundation.recovery import BackupManager
from app.foundation.storage import Store, connect

from test_foundation_restart import foundation, principal, synthetic_profile


class MailDouble:
    def __init__(self):
        self.outcome = MailOutcome.SENT
        self.sent = []

    def send(self, recipient, subject, body):
        self.sent.append((recipient, subject, body))
        return self.outcome


@pytest.fixture
def delivery(foundation, principal):
    store, ledger, audit, _ = foundation
    profile = synthetic_profile()
    store.confirm_profile(principal, profile, expected_version=None, operation_id=OperationId("create"))
    mail = MailDouble()
    item = DeliveryItem(ListingId("job-1"), "text-v1", "Python analyst", "Python evidence.", "https://example.test/1")
    result = ScanResult(ScanId("scan-1"), profile.profile_id, profile.id, ScanStatus.SUCCEEDED, (item,))
    return DeliveryService(store, mail), mail, result


def enable(service, principal, result, *, address="student@example.test", revision=0):
    return service.configure_delivery(
        principal, result.profile_id, recipient=address, enabled=True,
        expected_revision=revision, operation_id=OperationId(f"enable-{revision}"),
    )


def test_local_results_survive_restart_and_email_is_off(delivery, foundation, principal):
    service, mail, result = delivery
    store, ledger, audit, _ = foundation
    service.save_result(principal, result)
    service.save_result(principal, result)
    reopened = DeliveryService(Store(store.volume, audit, ledger), mail)
    assert reopened.in_app_result(principal, result.profile_id, result.run_id) == result
    assert reopened.deliver(principal, result.profile_id, result.run_id).status == DeliveryStatus.SKIPPED
    assert mail.sent == []

    unrelated = Principal(PrincipalId("other"))
    with pytest.raises(AppError, match="forbidden"):
        reopened.in_app_result(unrelated, result.profile_id, result.run_id)
    with pytest.raises(AppError, match="conflict"):
        reopened.save_result(principal, replace(result, items=()))


def test_email_uses_explicit_validated_recipient_and_consent_revocation(delivery, foundation, principal):
    service, mail, result = delivery
    _, _, audit, _ = foundation
    with pytest.raises(AppError, match="validation"):
        enable(service, principal, result, address="to@example.test\nBcc: other@example.test")
    assert not service.settings(principal, result.profile_id).enabled
    enabled = enable(service, principal, result, address="student@EXAMPLE.TEST")
    assert not any(enabled.recipient in event.encode().decode() for event in audit.events.values())
    with pytest.raises(AppError, match="conflict"):
        service.configure_delivery(
            principal, result.profile_id, recipient=None, enabled=False,
            expected_revision=0, operation_id=OperationId("stale-revoke"),
        )
    service.save_result(principal, result)
    sent = service.deliver(principal, result.profile_id, result.run_id)
    assert sent.status == DeliveryStatus.SENT
    assert sent.consent_revision == enabled.revision
    assert mail.sent == [
        ("student@example.test", "Job Agent scan results",
         "Python analyst\nPython evidence.\nhttps://example.test/1"),
    ]
    service.configure_delivery(
        principal, result.profile_id, recipient=enabled.recipient, enabled=False,
        expected_revision=enabled.revision, operation_id=OperationId("revoke"),
    )
    later = replace(result, run_id=ScanId("scan-2"))
    service.save_result(principal, later)
    assert service.deliver(principal, later.profile_id, later.run_id).status == DeliveryStatus.SKIPPED
    assert len(mail.sent) == 1


def test_uncertain_outcome_survives_restart_and_suppresses_unchanged_listing(delivery, foundation, principal):
    service, mail, result = delivery
    store, ledger, audit, _ = foundation
    enable(service, principal, result)
    mail.outcome = MailOutcome.UNCERTAIN
    service.save_result(principal, result)
    receipt = service.deliver(principal, result.profile_id, result.run_id)
    assert receipt.status == DeliveryStatus.UNCERTAIN
    reopened = DeliveryService(Store(store.volume, audit, ledger), mail)
    assert reopened.deliver(principal, result.profile_id, result.run_id) == receipt
    repeated = replace(result, run_id=ScanId("scan-2"))
    reopened.save_result(principal, repeated)
    assert reopened.deliver(principal, repeated.profile_id, repeated.run_id).status == DeliveryStatus.SKIPPED
    assert reopened.in_app_result(principal, repeated.profile_id, repeated.run_id) == repeated
    assert len(mail.sent) == 1

    mail.outcome = MailOutcome.SENT
    changed = replace(result, run_id=ScanId("scan-3"), items=(replace(result.items[0], content_version="text-v2"),))
    reopened.save_result(principal, changed)
    assert reopened.deliver(principal, changed.profile_id, changed.run_id).status == DeliveryStatus.SENT
    assert len(mail.sent) == 2
    changed_again = replace(changed, run_id=ScanId("scan-4"))
    reopened.save_result(principal, changed_again)
    assert reopened.deliver(principal, changed_again.profile_id, changed_again.run_id).status == DeliveryStatus.SKIPPED
    assert len(mail.sent) == 2


def test_interrupted_send_is_uncertain_and_is_never_replayed(delivery, foundation, principal):
    service, mail, result = delivery
    store, ledger, audit, _ = foundation
    enable(service, principal, result)
    service.save_result(principal, result)
    with connect(store.database) as db:
        db.execute(
            "INSERT INTO delivery_attempts(run_id,attempt_id,consent_revision,recipient,status) VALUES (?, ?, ?, ?, ?)",
            (result.run_id, "interrupted", 1, "student@example.test", "sending"),
        )
        db.execute("INSERT INTO delivery_attempt_items VALUES (?, ?, ?)", (result.run_id, "job-1", "text-v1"))
    reopened = DeliveryService(Store(store.volume, audit, ledger), mail)
    reopened.recover_interrupted(principal, result.profile_id)
    assert reopened.deliver(principal, result.profile_id, result.run_id).status == DeliveryStatus.UNCERTAIN
    assert not mail.sent


def test_audit_or_smtp_failure_keeps_in_app_results(delivery, foundation, principal):
    service, mail, result = delivery
    _, _, audit, _ = foundation
    enable(service, principal, result)
    audit.fail_once = True
    service.save_result(principal, result)
    assert service.deliver(principal, result.profile_id, result.run_id).status == DeliveryStatus.FAILED
    assert not mail.sent
    assert service.in_app_result(principal, result.profile_id, result.run_id) == result

    mail.outcome = MailOutcome.FAILED
    later = replace(result, run_id=ScanId("scan-2"))
    service.save_result(principal, later)
    assert service.deliver(principal, later.profile_id, later.run_id).status == DeliveryStatus.FAILED
    assert len(mail.sent) == 1
    assert service.in_app_result(principal, later.profile_id, later.run_id) == later


def test_failed_and_stale_scan_results_remain_visible_without_email(delivery, principal):
    service, mail, result = delivery
    enable(service, principal, result)
    records = (
        replace(result, status=ScanStatus.FAILED),
        replace(result, run_id=ScanId("scan-2"), status=ScanStatus.PARTIAL,
                items=(replace(result.items[0], stale=True),)),
        replace(result, run_id=ScanId("scan-3"), items=()),
    )
    for scan in records:
        service.save_result(principal, scan)
        assert service.in_app_result(principal, scan.profile_id, scan.run_id) == scan
        assert service.deliver(principal, scan.profile_id, scan.run_id).status == DeliveryStatus.SKIPPED
    assert not mail.sent


def test_concurrent_calls_share_one_delivery_attempt(delivery, principal):
    service, mail, result = delivery
    enable(service, principal, result)
    service.save_result(principal, result)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(
            lambda _: service.deliver(principal, result.profile_id, result.run_id), range(2),
        ))
    assert results[0] == results[1]
    assert results[0].status == DeliveryStatus.SENT
    assert len(mail.sent) == 1


def test_legacy_database_upgrade_keeps_profile_and_verifies_old_schema_backup(foundation, principal):
    store, ledger, audit, open_volume = foundation
    profile = synthetic_profile()
    store.confirm_profile(principal, profile, expected_version=None, operation_id=OperationId("legacy"))
    with connect(store.database) as db:
        db.executescript(
            "DROP TABLE delivery_attempt_items; DROP TABLE delivery_attempts;"
            " DROP TABLE delivery_settings; DROP TABLE scan_results; PRAGMA user_version = 1;"
        )
    reopened = Store(store.volume, audit, ledger)
    service = DeliveryService(reopened)
    assert reopened.confirmed_profile(principal, profile.profile_id) == profile
    with pytest.raises(AppError, match="unavailable"):
        service.settings(principal, profile.profile_id)
    manager = BackupManager(ledger, b"k" * 32)
    manager.upgrade_delivery_schema(reopened)
    assert not service.settings(principal, profile.profile_id).enabled
    assert reopened.confirmed_profile(principal, profile.profile_id) == profile
    (snapshot,) = ledger.volume.root.glob("*/manifest.json")
    legacy_backup = manager.verify(snapshot.parent.name)
    with connect(snapshot.parent / "app.sqlite3", write=False) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
    restored_volume = open_volume("legacy-restore")
    manager.restore(legacy_backup.id, restored_volume)
    restored = Store(restored_volume, audit, ledger)
    assert restored.confirmed_profile(principal, profile.profile_id) == profile


def test_smtp_uses_verified_tls_and_marks_disconnect_after_send_uncertain(monkeypatch):
    received = {}

    class SMTPDouble:
        def __init__(self, host, port, *, timeout, context):
            assert host == "relay.example.test"
            assert port == 465 and timeout == 5
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
            assert context.minimum_version == ssl.TLSVersion.TLSv1_2

        def login(self, username, password):
            assert (username, password) == ("synthetic-relay", "synthetic-secret")

        def send_message(self, message, *, from_addr, to_addrs):
            received.update(sender=from_addr, targets=to_addrs, text=message.get_content())
            raise smtplib.SMTPServerDisconnected

        def close(self):
            pass

    monkeypatch.setattr("app.delivery.smtp.smtplib.SMTP_SSL", SMTPDouble)
    transport = SmtpTransport(
        "relay.example.test", "agent@example.test", lambda: ("synthetic-relay", "synthetic-secret"),
    )
    assert transport.send("student@example.test", "Results", "Synthetic.") == MailOutcome.UNCERTAIN
    assert received == {"sender": "agent@example.test", "targets": ["student@example.test"], "text": "Synthetic.\n"}
    received.clear()
    assert replace(transport, credentials=lambda: None).send(
        "student@example.test", "Results", "Synthetic.",
    ) == MailOutcome.FAILED
    assert not received


def test_smtp_relay_preflight_authenticates_without_submitting_mail(monkeypatch):
    client = Mock()
    client.sock = Mock(spec=ssl.SSLSocket)
    client.sock.version.return_value = "TLSv1.3"
    monkeypatch.setattr("app.delivery.smtp.smtplib.SMTP_SSL", lambda *args, **kwargs: client)
    transport = SmtpTransport(
        "relay.example.test", "agent@example.test", lambda: ("synthetic-user", "synthetic-password"),
    )

    result = transport.check_relay()
    assert result.tls_version == "TLSv1.3" and result.authenticated
    client.ehlo_or_helo_if_needed.assert_called_once()
    client.login.assert_called_once_with("synthetic-user", "synthetic-password")
    client.send_message.assert_not_called()
    client.close.assert_called_once()

    client.login.side_effect = smtplib.SMTPAuthenticationError(535, b"private server reply")
    with pytest.raises(AppError, match="^unauthorized$"):
        transport.check_relay()
    client.send_message.assert_not_called()


def test_unencodable_result_fails_delivery_before_smtp_connection(delivery, foundation, principal, monkeypatch):
    _, _, result = delivery
    store, _, _, _ = foundation
    connect_relay = Mock()
    monkeypatch.setattr("app.delivery.smtp.smtplib.SMTP_SSL", connect_relay)
    transport = SmtpTransport("relay.example.test", "agent@example.test")
    service = DeliveryService(store, transport)
    enable(service, principal, result)
    broken = replace(result, items=(replace(result.items[0], summary="bad\ud800"),))
    service.save_result(principal, broken)

    attempt = service.deliver(principal, result.profile_id, result.run_id)
    assert attempt.status == DeliveryStatus.FAILED
    assert service.attempt(principal, result.profile_id, result.run_id) == attempt
    assert service.in_app_result(principal, result.profile_id, result.run_id) == broken
    connect_relay.assert_not_called()


def test_smtp_preserves_unicode_text_and_classifies_credential_encoding(monkeypatch):
    client = Mock()
    client.send_message.return_value = {}
    monkeypatch.setattr("app.delivery.smtp.smtplib.SMTP_SSL", lambda *args, **kwargs: client)
    transport = SmtpTransport("relay.example.test", "agent@example.test")

    assert transport.send("student@example.test", "Café jobs", "Café analyst.") == MailOutcome.SENT
    (message,) = client.send_message.call_args.args
    assert str(message["Subject"]) == "Café jobs"
    assert message.get_content() == "Café analyst.\n"

    client.send_message.reset_mock()
    client.login.side_effect = lambda username, password: password.encode("ascii")
    with_invalid_credentials = replace(transport, credentials=lambda: ("synthetic-user", "☕"))
    assert with_invalid_credentials.send(
        "student@example.test", "Results", "Synthetic."
    ) == MailOutcome.FAILED
    client.send_message.assert_not_called()


def test_restore_never_reactivates_email_consent_from_an_older_backup(delivery, foundation, principal):
    service, mail, result = delivery
    store, ledger, audit, open_volume = foundation
    previous = enable(service, principal, result)
    manager = BackupManager(ledger, b"k" * 32)
    backup = manager.backup(store)
    service.configure_delivery(
        principal, result.profile_id, recipient=previous.recipient, enabled=False,
        expected_revision=previous.revision, operation_id=OperationId("revoke"),
    )

    restored_volume = open_volume("restored")
    manager.restore(backup.id, restored_volume)
    restored = DeliveryService(Store(restored_volume, audit, ledger), mail)
    settings = restored.settings(principal, result.profile_id)
    assert not settings.enabled
    restored.save_result(principal, result)
    assert restored.deliver(principal, result.profile_id, result.run_id).status == DeliveryStatus.SKIPPED
    assert mail.sent == []

    enable(restored, principal, result, revision=settings.revision)
    later = replace(result, run_id=ScanId("new-scan"))
    restored.save_result(principal, later)
    assert restored.deliver(principal, later.profile_id, later.run_id).status == DeliveryStatus.SENT
    assert len(mail.sent) == 1
