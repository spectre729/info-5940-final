"""Redacted audit receipts over a local socket owned by a separate OS identity."""

import json
import os
import re
import socket
import sqlite3
import stat
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from app.contracts.types import AppError, ErrorCode, OperationId

AUDITED_ACTIONS = frozenset(("confirm_profile", "delete_profile", "set_listing_status"))


@dataclass(frozen=True, slots=True)
class AuditEvent:
    operation_id: OperationId
    actor_id: str
    action: str
    object_id: str
    version: str

    def encode(self) -> bytes:
        fields = asdict(self)
        if self.action not in AUDITED_ACTIONS or any(
            not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,96}", value)
            for value in fields.values()
        ):
            raise AppError(ErrorCode.VALIDATION)
        return json.dumps(fields, separators=(",", ":"), sort_keys=True).encode()


class AuditSink(Protocol):
    def append(self, event: AuditEvent) -> None:
        """Return only once the collector has durably acknowledged this event."""


@dataclass(frozen=True, slots=True)
class UnixAuditSink:
    socket_path: Path
    collector_uid: int

    def append(self, event: AuditEvent) -> None:
        event_bytes = event.encode()
        try:
            parent = self.socket_path.parent.lstat()
            endpoint = self.socket_path.lstat()
            if (
                self.collector_uid == os.geteuid()
                or not stat.S_ISDIR(parent.st_mode)
                or parent.st_uid != self.collector_uid
                or parent.st_mode & 0o022
                or not stat.S_ISSOCK(endpoint.st_mode)
                or endpoint.st_uid != self.collector_uid
                or endpoint.st_mode & 0o007
            ):
                raise OSError
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(2)
                client.connect(str(self.socket_path))
                client.sendall(event_bytes + b"\n")
                with client.makefile("rb") as reply_file:
                    reply = reply_file.readline(128)
            if reply != f"{event.operation_id}\n".encode():
                raise OSError
        except OSError:
            raise AppError(ErrorCode.UNAVAILABLE, event.operation_id) from None


def serve(socket_path: Path, journal: Path, group_id: int) -> None:
    """Run in the collector account with private journal and protected socket directories."""
    if journal.exists() and journal.lstat().st_mode & 0o077:
        raise AppError(ErrorCode.UNAVAILABLE)
    if any(
        not path.is_dir() or path.lstat().st_uid != os.geteuid() or path.lstat().st_mode & mask
        for path, mask in ((journal.parent, 0o077), (socket_path.parent, 0o022))
    ):
        raise AppError(ErrorCode.UNAVAILABLE)
    fd = os.open(journal, os.O_CREAT | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(journal)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS audit("
            "operation_id TEXT PRIMARY KEY, event BLOB NOT NULL, received_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(str(socket_path))
            try:
                os.chown(socket_path, -1, group_id)
                os.chmod(socket_path, 0o660)
                server.listen(4)
                while True:
                    client, _ = server.accept()
                    with client:
                        try:
                            client.settimeout(2)
                            with client.makefile("rb") as stream:
                                raw = stream.readline(1024)
                            event = AuditEvent(**json.loads(raw))
                            canonical = event.encode()
                            with db:
                                db.execute(
                                    "INSERT OR IGNORE INTO audit(operation_id, event) VALUES (?, ?)",
                                    (event.operation_id, canonical),
                                )
                                (stored,) = db.execute(
                                    "SELECT event FROM audit WHERE operation_id = ?", (event.operation_id,),
                                ).fetchone()
                                if stored != canonical:
                                    raise AppError(ErrorCode.CONFLICT)
                            client.sendall(f"{event.operation_id}\n".encode())
                        except (AppError, OSError, ValueError, TypeError, sqlite3.Error):
                            continue
            finally:
                socket_path.unlink()


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Run the local audit collector as its own OS user.")
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--client-group-id", required=True, type=int)
    args = parser.parse_args()
    serve(args.socket, args.journal, args.client_group_id)
