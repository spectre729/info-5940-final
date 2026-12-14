"""Local browser session and private storage boundaries."""

import hmac
import os
import plistlib
import secrets
import ssl
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from ipaddress import ip_address
from pathlib import Path
from threading import Lock
from typing import Callable

from app.contracts.types import AppError, ErrorCode, Principal


@dataclass(frozen=True, slots=True)
class SessionTokens:
    session: str
    csrf: str


class LocalSessions:
    """One active local session. A restart invalidates all issued credentials."""

    def __init__(self, principal: Principal, *, clock: Callable[[], float] = time.monotonic):
        self._principal = principal
        self._clock = clock
        self._lock = Lock()
        self._bootstrap: tuple[bytes, float] | None = None
        self._bootstrap_failures = 0
        self._session: tuple[bytes, bytes, float] | None = None

    def issue_bootstrap(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._bootstrap = (_digest(token), self._clock() + 120)
            self._bootstrap_failures = 0
        return token

    def exchange(self, bootstrap: str) -> SessionTokens:
        with self._lock:
            pending = self._bootstrap
            if pending is None or self._clock() >= pending[1]:
                raise AppError(ErrorCode.UNAUTHORIZED)
            if not _matches(bootstrap, pending[0]):
                self._bootstrap_failures += 1
                if self._bootstrap_failures >= 5:
                    self._bootstrap = None
                raise AppError(ErrorCode.UNAUTHORIZED)
            self._bootstrap = None
            tokens = SessionTokens(secrets.token_urlsafe(32), secrets.token_urlsafe(32))
            self._session = (_digest(tokens.session), _digest(tokens.csrf), self._clock() + 3600)
            return tokens

    def authenticate(
        self, session: str, *, write: bool = False, csrf: str | None = None,
    ) -> Principal:
        with self._lock:
            active = self._session
            if active is None or self._clock() >= active[2] or not _matches(session, active[0]):
                raise AppError(ErrorCode.UNAUTHORIZED)
            if write and (csrf is None or not _matches(csrf, active[1])):
                raise AppError(ErrorCode.FORBIDDEN)
            return self._principal

    def revoke(self, session: str, *, csrf: str) -> None:
        with self._lock:
            active = self._session
            if active is None or self._clock() >= active[2] or not _matches(session, active[0]):
                raise AppError(ErrorCode.UNAUTHORIZED)
            if not _matches(csrf, active[1]):
                raise AppError(ErrorCode.FORBIDDEN)
            self._session = None


class CredentialPurpose(StrEnum):
    ADZUNA_APP_ID = "adzuna-app-id"
    ADZUNA_APP_KEY = "adzuna-app-key"
    USAJOBS_KEY = "usajobs-key"
    USAJOBS_USER_AGENT = "usajobs-user-agent"
    MODEL_KEY = "model-key"
    SMTP_PASSWORD = "smtp-password"
    BACKUP_INTEGRITY_KEY = "backup-integrity-key"


def macos_credential(purpose: CredentialPurpose) -> bytes:
    """Read one provisioned credential without logging its value."""
    if sys.platform != "darwin" or not isinstance(purpose, CredentialPurpose):
        raise AppError(ErrorCode.UNAVAILABLE)
    try:
        result = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", "info-5940-job-agent",
             "-a", purpose.value, "-w"],
            capture_output=True, check=True, timeout=5,
        )
        value = result.stdout.removesuffix(b"\n")
        if not value:
            raise ValueError
        return value
    except (subprocess.SubprocessError, OSError, ValueError):
        raise AppError(ErrorCode.UNAVAILABLE) from None


def _digest(value: str) -> bytes:
    return sha256(value.encode()).digest()


def _matches(value: str, digest: bytes) -> bool:
    return len(value) <= 128 and hmac.compare_digest(_digest(value), digest)


def local_tls_context(host: str, certificate: Path, private_key: Path) -> ssl.SSLContext:
    """Build the server-side context for the app's trusted loopback listener."""
    try:
        if not ip_address(host).is_loopback:
            raise ValueError
        key_info = private_key.lstat()
        if not stat.S_ISREG(key_info.st_mode) or key_info.st_uid != os.geteuid() or key_info.st_mode & 0o077:
            raise ValueError
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certificate, private_key)
        return context
    except (OSError, ValueError):
        raise AppError(ErrorCode.UNAVAILABLE) from None


@dataclass(frozen=True, slots=True)
class PrivateVolume:
    """A private directory backed by an externally verified encrypted volume.

    The deployment adapter must attest the mounted volume and return its stable
    identity. A directory name, permission bits or a configured flag cannot do so.
    """

    root: Path
    checkout: Path
    attest: Callable[[Path], str | None]
    identity: str

    @classmethod
    def open(
        cls, root: Path, checkout: Path, attest: Callable[[Path], str | None],
    ) -> "PrivateVolume":
        try:
            resolved = root.resolve(strict=True)
            private_root = cls(resolved, checkout.resolve(), attest, attest(resolved) or "")
            private_root.check()
            return private_root
        except OSError:
            raise AppError(ErrorCode.UNAVAILABLE) from None

    def check(self) -> None:
        try:
            info = self.root.lstat()
            if (
                not self.identity
                or self.root.is_relative_to(self.checkout)
                or self.root.resolve(strict=True) != self.root
                or not stat.S_ISDIR(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_mode & 0o077
                or self.attest(self.root) != self.identity
            ):
                raise AppError(ErrorCode.UNAVAILABLE)
        except OSError:
            raise AppError(ErrorCode.UNAVAILABLE) from None


def attest_macos_volume(root: Path) -> str | None:
    """Return the UUID of a mounted, unlocked, password-protected APFS volume."""
    if sys.platform != "darwin":
        return None
    try:
        mount = root
        device = root.stat().st_dev
        while mount.parent != mount and mount.parent.stat().st_dev == device:
            mount = mount.parent
        result = subprocess.run(
            ["/usr/sbin/diskutil", "info", "-plist", str(mount)],
            capture_output=True, check=True, timeout=5,
        )
        info = plistlib.loads(result.stdout)
        mount_point = info.get("MountPoint")
        volume_id = info.get("VolumeUUID")
        if (
            info.get("Encryption") is True
            and info.get("FileVault") is True
            and info.get("Locked") is False
            and isinstance(mount_point, str)
            and Path(mount_point).resolve() == mount
            and isinstance(volume_id, str)
            and volume_id
        ):
            return volume_id
        return None
    except (subprocess.SubprocessError, OSError, ValueError, TypeError, AttributeError, plistlib.InvalidFileException):
        return None
