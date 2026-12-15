"""A TLS-only transport with conservative handling of ambiguous SMTP replies."""

import re
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from enum import StrEnum
from typing import Callable, Protocol

from app.contracts.types import AppError, ErrorCode


class MailOutcome(StrEnum):
    SENT = "sent"
    FAILED = "failed"
    UNCERTAIN = "uncertain"


class MailTransport(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> MailOutcome: ...


@dataclass(frozen=True, slots=True)
class RelayCheck:
    tls_version: str
    authenticated: bool


_MAILBOX = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?")


def validated_mailbox(address: str) -> str:
    """Accept a single plain mailbox without header syntax or SMTPUTF8."""
    if not isinstance(address, str) or len(address) > 254 or _MAILBOX.fullmatch(address) is None:
        raise ValueError("Invalid mailbox")
    local, domain = address.rsplit("@", 1)
    if (
        len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local
        or any(len(label) > 63 for label in domain.split("."))
    ):
        raise ValueError("Invalid mailbox")
    return f"{local}@{domain.lower()}"


@dataclass(frozen=True, slots=True)
class SmtpTransport:
    host: str
    sender: str
    credentials: Callable[[], tuple[str, str] | None] | None = field(default=None, repr=False)
    port: int = 465
    timeout_seconds: float = 5

    def __post_init__(self) -> None:
        validated_mailbox(self.sender)
        if (
            not isinstance(self.host, str) or not 1 <= len(self.host) <= 253
            or any(ch.isspace() for ch in self.host)
            or type(self.port) is not int or not 1 <= self.port <= 65535
            or not 0 < self.timeout_seconds <= 10
        ):
            raise ValueError("Invalid SMTP configuration")

    def _connect(self) -> smtplib.SMTP_SSL:
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout_seconds, context=context)

    def _authenticate(self, client: smtplib.SMTP_SSL) -> bool:
        if self.credentials is None:
            return False
        credential = self.credentials()
        if credential is None:
            raise AppError(ErrorCode.UNAVAILABLE)
        client.login(*credential)
        return True

    def check_relay(self) -> RelayCheck:
        """Check TLS, the SMTP greeting and configured authentication without submitting mail."""
        client = None
        try:
            client = self._connect()
            client.ehlo_or_helo_if_needed()
            tls_version = client.sock.version() if isinstance(client.sock, ssl.SSLSocket) else None
            if not tls_version:
                raise AppError(ErrorCode.UNAVAILABLE)
            return RelayCheck(tls_version, self._authenticate(client))
        except smtplib.SMTPAuthenticationError:
            raise AppError(ErrorCode.UNAUTHORIZED) from None
        except (OSError, smtplib.SMTPException, UnicodeError):
            raise AppError(ErrorCode.UNAVAILABLE) from None
        finally:
            _close(client)

    def send(self, recipient: str, subject: str, body: str) -> MailOutcome:
        client = None
        sending = False
        try:
            address = validated_mailbox(recipient)
            msg = EmailMessage()
            msg["From"] = self.sender
            msg["To"] = address
            msg["Subject"] = subject
            msg.set_content(body)
            client = self._connect()
            self._authenticate(client)
            sending = True
            refused = client.send_message(msg, from_addr=self.sender, to_addrs=[address])
            return MailOutcome.FAILED if refused else MailOutcome.SENT
        except smtplib.SMTPResponseException as error:
            return MailOutcome.FAILED if 400 <= error.smtp_code < 600 or not sending else MailOutcome.UNCERTAIN
        except smtplib.SMTPRecipientsRefused:
            return MailOutcome.FAILED
        except (AppError, OSError, smtplib.SMTPException, ValueError):
            return MailOutcome.UNCERTAIN if sending else MailOutcome.FAILED
        finally:
            _close(client)


def _close(client: smtplib.SMTP_SSL | None) -> None:
    if client is not None:
        try:
            client.close()
        except OSError:
            pass


def main() -> int:
    from argparse import ArgumentParser
    from pathlib import Path
    from tomllib import load

    from app.foundation.access import CredentialPurpose, macos_credential

    parser = ArgumentParser(description="Check a relay over implicit TLS without sending mail.")
    parser.add_argument("--config", required=True, type=Path, help="Local TOML file with an SMTP section")
    args = parser.parse_args()
    try:
        with args.config.open("rb") as stream:
            smtp = load(stream)["smtp"]
        if (
            not isinstance(smtp, dict) or smtp.keys() - {"enabled", "host", "port", "sender", "username"}
            or type(smtp.get("enabled", False)) is not bool
        ):
            raise ValueError
        username = smtp.get("username")
        if username is not None and (
            not isinstance(username, str) or not 1 <= len(username) <= 254
            or any(ch in username for ch in "\r\n")
        ):
            raise ValueError

        def credentials() -> tuple[str, str]:
            assert username is not None
            try:
                password = macos_credential(CredentialPurpose.SMTP_PASSWORD).decode("utf-8")
            except UnicodeDecodeError:
                raise AppError(ErrorCode.UNAVAILABLE) from None
            return username, password

        transport = SmtpTransport(
            smtp["host"], smtp["sender"], credentials if username is not None else None,
            port=smtp.get("port", 465),
        )
    except (OSError, KeyError, ValueError, TypeError):
        print("SMTP needs a valid local configuration. See config/example.toml.")
        return 2
    try:
        check = transport.check_relay()
    except AppError as error:
        print(f"SMTP preflight failed ({error.code.value}).")
        return 1
    print(f"Certificate and SMTP greeting verified over {check.tls_version}.")
    print("SMTP authentication verified." if check.authenticated else "SMTP authentication was not configured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
