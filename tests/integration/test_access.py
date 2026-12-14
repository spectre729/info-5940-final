import os
import plistlib
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from app.contracts.types import AppError, OperationId, Principal, PrincipalId
from app.foundation.access import LocalSessions, PrivateVolume, attest_macos_volume, local_tls_context
from app.foundation.audit import AuditEvent, UnixAuditSink


def test_bootstrap_is_single_use_and_writes_require_csrf():
    principal = Principal(PrincipalId("student"))
    now = 0
    sessions = LocalSessions(principal, clock=lambda: now)
    first = sessions.issue_bootstrap()
    tokens = sessions.exchange(first)
    with pytest.raises(AppError, match="unauthorized"):
        sessions.exchange(first)
    assert sessions.authenticate(tokens.session) == principal
    with pytest.raises(AppError, match="forbidden"):
        sessions.authenticate(tokens.session, write=True)
    assert sessions.authenticate(tokens.session, write=True, csrf=tokens.csrf) == principal
    now = 3600
    with pytest.raises(AppError, match="unauthorized"):
        sessions.authenticate(tokens.session)


def test_private_volume_requires_live_attestation_and_private_directory(tmp_path):
    root = tmp_path / "data"
    root.mkdir(mode=0o700)
    encrypted = None
    with pytest.raises(AppError, match="unavailable"):
        PrivateVolume.open(root, tmp_path / "checkout", lambda _: encrypted)
    encrypted = "encrypted-mount"
    volume = PrivateVolume.open(root, tmp_path / "checkout", lambda _: encrypted)
    root.chmod(0o755)
    with pytest.raises(AppError, match="unavailable"):
        volume.check()
    root.chmod(0o700)
    encrypted = None
    with pytest.raises(AppError, match="unavailable"):
        volume.check()


def test_audit_cannot_use_app_identity_or_record_private_text(tmp_path):
    event = AuditEvent(OperationId("operation"), "student", "confirm_profile", "kyra", "v1")
    collector = UnixAuditSink(tmp_path / "audit.sock", os.geteuid())
    with pytest.raises(AppError, match="unavailable"):
        collector.append(event)
    private = AuditEvent(OperationId("operation"), "student", "confirm_profile", "private resume excerpt", "v1")
    with pytest.raises(AppError, match="validation"):
        private.encode()


def test_tls_rejects_non_loopback_and_missing_key(tmp_path):
    key = tmp_path / "key"
    cert = tmp_path / "cert"
    for host in ("0.0.0.0", "127.0.0.1"):
        with pytest.raises(AppError, match="unavailable"):
            local_tls_context(host, cert, key)


def test_macos_attestation_requires_password_protection(tmp_path, monkeypatch):
    monkeypatch.setattr("app.foundation.access.sys.platform", "darwin")
    password_protected = True

    def diskutil(command, **kwargs):
        result = plistlib.dumps({
            "MountPoint": command[-1],
            "Encryption": True,
            "FileVault": password_protected,
            "Locked": False,
            "VolumeUUID": "fake-volume-id",
        })
        return subprocess.CompletedProcess(command, 0, stdout=result)

    monkeypatch.setattr("app.foundation.access.subprocess.run", diskutil)
    assert attest_macos_volume(tmp_path.resolve()) == "fake-volume-id"
    password_protected = False
    assert attest_macos_volume(tmp_path.resolve()) is None


def test_collector_returns_same_receipt_after_replay():
    with TemporaryDirectory(prefix="b1-audit-", dir="/tmp") as directory:
        root = Path(directory)
        socket_path, journal = root / "events.sock", root / "audit.sqlite3"
        with _collector(socket_path, journal) as collector:
            event = AuditEvent(OperationId("op-1"), "student", "confirm_profile", "kyra", "v1")
            assert _receipt(socket_path, collector, event) == b"op-1\n"
            assert _receipt(socket_path, collector, event) == b"op-1\n"
            revised = AuditEvent(
                OperationId("op-2"), "student", "confirm_profile", "kyra", "v2",
                before_version="v1", after_version="v2",
            )
            assert _receipt(socket_path, collector, revised) == b"op-2\n"
            with sqlite3.connect(journal) as db:
                assert db.execute("SELECT event FROM audit ORDER BY operation_id").fetchall() == [
                    (event.encode(),), (revised.encode(),),
                ]


@pytest.mark.parametrize("stop_signal", [signal.SIGTERM, signal.SIGKILL])
def test_collector_recovers_abandoned_socket_after_termination(stop_signal):
    with TemporaryDirectory(prefix="b1-audit-", dir="/tmp") as directory:
        root = Path(directory)
        socket_path, journal = root / "events.sock", root / "audit.sqlite3"
        event = AuditEvent(OperationId("op-1"), "student", "confirm_profile", "kyra", "v1")
        with _collector(socket_path, journal) as first:
            assert _receipt(socket_path, first, event) == b"op-1\n"
            first.send_signal(stop_signal)
            assert first.wait(timeout=5) == -stop_signal
        assert socket_path.is_socket()

        with _collector(socket_path, journal) as restarted:
            assert _receipt(socket_path, restarted, event) == b"op-1\n"
            next_event = AuditEvent(OperationId("op-2"), "student", "confirm_profile", "kyra", "v2")
            assert _receipt(socket_path, restarted, next_event) == b"op-2\n"
            with sqlite3.connect(journal) as db:
                assert db.execute("SELECT count(*) FROM audit").fetchone() == (2,)


def test_collector_does_not_replace_live_or_non_socket_path():
    with TemporaryDirectory(prefix="b1-audit-", dir="/tmp") as directory:
        root = Path(directory)
        socket_path, journal = root / "events.sock", root / "audit.sqlite3"
        command = _collector_command(socket_path, journal)
        socket_path.write_text("Keep this file.")
        result = subprocess.run(command, capture_output=True, timeout=5)
        assert result.returncode != 0
        assert socket_path.read_text() == "Keep this file."
        socket_path.unlink()

        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as legacy_listener:
            legacy_listener.bind(str(socket_path))
            legacy_listener.listen(1)
            before = socket_path.stat()
            result = subprocess.run(command, capture_output=True, timeout=5)
            assert result.returncode != 0
            assert os.path.samestat(socket_path.stat(), before)
        socket_path.unlink()

        with _collector(socket_path, journal) as first:
            event = AuditEvent(OperationId("op-1"), "student", "confirm_profile", "kyra", "v1")
            assert _receipt(socket_path, first, event) == b"op-1\n"
            before = socket_path.stat()
            result = subprocess.run(command, capture_output=True, timeout=5)
            assert result.returncode != 0
            assert os.path.samestat(socket_path.stat(), before)
            assert _receipt(socket_path, first, event) == b"op-1\n"


def _collector_command(socket_path, journal):
    return [
        sys.executable, "-m", "app.foundation.audit", "--socket", str(socket_path),
        "--journal", str(journal), "--client-group-id", str(os.getegid()),
    ]


@contextmanager
def _collector(socket_path, journal):
    with subprocess.Popen(
        _collector_command(socket_path, journal), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    ) as collector:
        try:
            yield collector
        finally:
            if collector.poll() is None:
                collector.terminate()
                collector.wait(timeout=5)


def _receipt(socket_path, collector, event):
    deadline = time.monotonic() + 5
    while True:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(2)
            try:
                client.connect(str(socket_path))
            except (FileNotFoundError, ConnectionRefusedError):
                if collector.poll() is not None:
                    pytest.fail(collector.stderr.read().decode())
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.01)
                continue
            client.sendall(event.encode() + b"\n")
            with client.makefile("rb") as response:
                return response.readline()
