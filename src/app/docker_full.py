"""Run the full application on host-attested encrypted Docker bind mounts."""

import argparse
import asyncio
import json
import logging
import os
import re
import socket
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Thread
from uuid import UUID

import fcntl
import uvicorn

from app.contracts.types import AppError, ErrorCode, Principal, PrincipalId
from app.delivery.service import DeliveryService
from app.discovery.manual import sample_jobs
from app.discovery.sources import SEARCH_URLS, SourceClient
from app.docker_demo import GROUP, RECEIVER_UID, SAFE_ERRORS, SECRETS, TOKEN_SOCKET, serve_token
from app.foundation.access import CredentialPurpose, PrivateVolume, local_tls_context
from app.foundation.audit import UnixAuditSink, _listen, serve as serve_audit
from app.foundation.recovery import BackupManager, DeletionLedger
from app.foundation.storage import Store
from app.main import _smtp, create_app
from app.model_gateway.client import Gemini, ModelGateway
from app.model_gateway.openai import MODEL as TERRA_MODEL, Terra
from app.web.routes import Backend

ROOT = Path("/var/lib/full")
ROLES = ("primary", "recovery", "checkpoint")
ATTESTATION = SECRETS / "full_attestation"
AUDIT = Path("/run/demo-receiver/audit.sock")
JOURNAL = Path("/var/lib/receiver/full-audit.sqlite3")
logger = logging.getLogger(__name__)
SLOT = re.compile(r"(?:active|restored(?:-[a-z0-9-]{1,32})?)")
SECRET_NAMES = {
    CredentialPurpose.ADZUNA_APP_ID: "adzuna_app_id",
    CredentialPurpose.ADZUNA_APP_KEY: "adzuna_api_key",
    CredentialPurpose.USAJOBS_KEY: "usajobs_api_key",
    CredentialPurpose.USAJOBS_USER_AGENT: "usajobs_email",
    CredentialPurpose.MODEL_KEY: "gemini_api_key",
    CredentialPurpose.SMTP_PASSWORD: "smtp_password",
    CredentialPurpose.BACKUP_INTEGRITY_KEY: "backup_integrity_key",
}


def mounts():
    with Path("/proc/self/mountinfo").open() as entries:
        return {fields[4]: fields[0] for line in entries if len(fields := line.split()) > 5}


def storage():
    manifest = json.loads(ATTESTATION.read_text())
    if set(manifest) != set(ROLES) or len(set(manifest.values())) != len(ROLES):
        raise AppError(ErrorCode.UNAVAILABLE)
    observed = mounts()
    volumes = {}
    for role in ROLES:
        root = ROOT / role
        mount_id = observed.get(str(root))
        ident = manifest[role]
        if not mount_id or not re.fullmatch("[A-Za-z0-9_-]{1,100}", ident):
            raise AppError(ErrorCode.UNAVAILABLE)

        def attest(path, root=root, role=role, mount_id=mount_id, ident=ident):
            marker = root / ".job-agent-volume"
            if (not path.is_relative_to(root) or mounts().get(str(root)) != mount_id
                    or marker.is_symlink() or marker.read_text() != f"{role}:{ident}\n"):
                return None
            return ident

        volumes[role] = PrivateVolume.open(root, Path.cwd(), attest)
    return volumes


def credential(purpose):
    return read_secret(SECRET_NAMES[purpose])


def read_secret(name):
    with (SECRETS / name).open("rb") as secret:
        value = secret.read(1025).rstrip(b"\r\n")
    if not value or len(value) > 1024:
        raise AppError(ErrorCode.UNAVAILABLE)
    return value


class ReplayModel:
    """Local model-shaped responses for the full-app rehearsal."""

    async def generate(self, instruction, data):
        payload = json.loads(data)
        if "sources" in payload:
            claims = []
            for index, source in enumerate(payload["sources"]):
                for raw in dict.fromkeys(source.splitlines()):
                    line = raw.strip().lstrip("-•* ").strip()
                    if line and len(line) <= 2000:
                        claims.append({"source": index, "excerpt": line, "fact_key": None})
            output = {"claims": claims[:100]}
        elif "Choose a unique ordered subset" in instruction:
            output = {"claim_ids": list(reversed(payload["claims"]))}
        elif "details" in payload:
            matches = []
            for claim_id, text in payload["claims"].items():
                for term in ("SQL", "Python", "Tableau", "analytics", "research", "design"):
                    pattern = re.compile(rf"(?<![\w+#]){term}(?![\w+#])", re.I)
                    for index, detail in enumerate(payload["details"]):
                        if pattern.search(text) and pattern.search(detail):
                            matches.append({"claim_id": claim_id, "detail": index, "shared_term": term})
                            break
            output = {"matches": matches[:20], "gaps": [], "unknowns": ["work authorization"]}
        else:
            output = {"searches": []}
        return json.dumps(output).encode()


def fixture():
    return json.dumps([
        {key: getattr(job, key) for key in
         ("source_id", "title", "employer", "location", "text", "posted", "work_arrangement")}
        for job in sample_jobs(datetime.now(UTC))
    ]).encode()


class FullBackend(Backend):
    def __init__(self, *args, backups, automatic_scans=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.backups = backups
        self.automatic_scans = automatic_scans
        self.backup_task = None
        self.recovery_health = {"last_verified_backup": None, "backup_error": False}

    def start(self):
        super().start()
        if not self.automatic_scans and self.active is not None:
            self.scans.recover_interrupted(self.principal, self.active)
        self.backup_task = asyncio.create_task(self._schedule_backups())

    def start_scheduler(self):
        if self.automatic_scans:
            super().start_scheduler()

    async def stop(self):
        if self.backup_task is not None:
            self.backup_task.cancel()
            await asyncio.gather(self.backup_task, return_exceptions=True)
        await super().stop()

    async def _schedule_backups(self):
        while True:
            try:
                verified = await asyncio.to_thread(backup_if_due, self.store, self.backups)
            except SAFE_ERRORS:
                logger.error("Full Docker backup failed; existing recovery copies were preserved.")
                self.recovery_health = {**self.recovery_health, "backup_error": True}
            else:
                self.recovery_health = {"last_verified_backup": verified.created_at, "backup_error": False}
            await asyncio.sleep(3600)


def backup_if_due(store, backups):
    manifests = []
    for entry in backups.ledger.volume.root.iterdir():
        if not re.fullmatch("[a-f0-9]{32}", entry.name):
            continue
        try:
            manifest = backups.verify(entry.name)
            manifests.append((datetime.fromisoformat(manifest.created_at), manifest))
        except SAFE_ERRORS:
            logger.warning("A recovery copy failed verification.")
    latest = max(manifests, key=lambda item: item[0])[1] if manifests else None
    if backups.is_due(latest, datetime.now(UTC)):
        return backups.verify(backups.backup(store).id)
    return latest


@contextmanager
def primary_lock(volume):
    fd = os.open(volume.root / ".full-app.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(fd, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def primary_slot(volume, slot):
    if not SLOT.fullmatch(slot):
        raise AppError(ErrorCode.VALIDATION)
    root = volume.root / slot
    if root.is_symlink():
        raise AppError(ErrorCode.UNAVAILABLE)
    root.mkdir(mode=0o700, exist_ok=True)
    return PrivateVolume.open(root, volume.checkout, volume.attest)


def live_gateway():
    provider = os.environ.get("FULL_MODEL_PROVIDER")
    if provider == "openai":
        key = read_secret("openai_api_key")
        logger.info("Full Docker live model provider=openai model=%s", TERRA_MODEL)
        return ModelGateway(Terra(lambda: key))
    if provider == "gemini":
        model = os.environ["DEMO_GEMINI_MODEL"]
        credential(CredentialPurpose.MODEL_KEY)
        logger.info("Full Docker live model provider=gemini model=%s", model)
        return ModelGateway(Gemini(model, lambda: credential(CredentialPurpose.MODEL_KEY)))
    raise AppError(ErrorCode.VALIDATION)


def run_app(store, backups):
    mode = os.environ.get("FULL_MODEL_MODE", "synthetic")
    enabled = frozenset(os.environ.get("FULL_LIVE_SOURCES", "").split(",")) - {""}
    smtp = json.loads(os.environ.get("FULL_SMTP_CONFIG", "{}"))
    if not enabled <= SEARCH_URLS.keys() or mode not in ("synthetic", "live"):
        raise AppError(ErrorCode.VALIDATION)
    if mode == "synthetic":
        if enabled or smtp.get("enabled"):
            raise AppError(ErrorCode.VALIDATION)
        gateway = ModelGateway(ReplayModel())
    else:
        gateway = live_gateway()
    backend = FullBackend(
        store, gateway, DeliveryService(store, _smtp(smtp, credential=credential)),
        Principal(PrincipalId("local-student")), backups=backups,
        automatic_scans=os.environ.get("FULL_MANUAL_SCANS") != "1",
        sources=SourceClient(credential) if enabled else None, enabled=enabled,
        fixture=fixture() if mode == "synthetic" else None, model_mode=mode,
    )
    port = int(os.environ.get("FULL_PORT", "8444"))
    if not 1024 <= port <= 65535:
        raise AppError(ErrorCode.VALIDATION)
    origin = f"https://127.0.0.1:{port}"
    app = create_app(backend, origin=origin)
    app.state.synthetic_preview = mode == "synthetic"
    key, cert = SECRETS / "tls_key", SECRETS / "tls_cert"
    # The host checks its secret permissions; Docker Desktop translates UID/mode
    # for file-backed secrets. Load the key into a process-private tmpfs file.
    private_key = TOKEN_SOCKET.parent / "tls.key"
    fd = os.open(private_key, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(key.read_bytes())
        tls = local_tls_context("127.0.0.1", cert, private_key)
        run = uvicorn.Config(app, host="0.0.0.0", port=8443, workers=1, proxy_headers=False,
                             access_log=False, ssl_certfile=str(cert), ssl_keyfile=str(private_key))
        run.load()
        run.ssl = tls
        with _listen(TOKEN_SOCKET, os.getegid()) as listener:
            Thread(target=serve_token, args=(listener, backend.sessions), daemon=True).start()
            uvicorn.Server(run).run()
    finally:
        private_key.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "audit", "token", "backup", "restore", "list-backups"))
    parser.add_argument("--backup-id")
    parser.add_argument("--destination", default="restored")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == "token":
            with socket.socket(socket.AF_UNIX) as peer:
                peer.settimeout(2)
                peer.connect(str(TOKEN_SOCKET))
                with peer.makefile("rb") as stream:
                    print(stream.read(128).decode("ascii"))
            return
        if args.action == "audit":
            if os.geteuid() != RECEIVER_UID:
                raise AppError(ErrorCode.UNAVAILABLE)
            serve_audit(AUDIT, JOURNAL, GROUP)
            return
        volumes = storage()
        slot = os.environ.get("FULL_PRIMARY_SLOT", "active")
        primary = primary_slot(volumes["primary"], slot)
        deletion_path = volumes["recovery"].root / "deletions.sqlite3"
        checkpoint_path = volumes["checkpoint"].root / "deletion-checkpoint.sqlite3"
        initialize = args.action == "serve" and not any(path.exists() or path.is_symlink() for path in (
            primary.root / "app.sqlite3", deletion_path, checkpoint_path,
        ))
        with primary_lock(volumes["primary"]):
            ledger = DeletionLedger(volumes["recovery"], volumes["checkpoint"], initialize=initialize)
            key = bytes.fromhex(credential(CredentialPurpose.BACKUP_INTEGRITY_KEY).decode("ascii"))
            backups = BackupManager(ledger, key)
            if args.action == "restore":
                backup_id = UUID(args.backup_id or "").hex
                if args.destination == "active":
                    raise AppError(ErrorCode.VALIDATION)
                destination = primary_slot(volumes["primary"], args.destination)
                restored = backups.restore(backup_id, destination)
                print(f"Restored {restored.id} to {args.destination}.")
                return
            if args.action == "list-backups":
                for entry in sorted(volumes["recovery"].root.iterdir()):
                    if re.fullmatch("[a-f0-9]{32}", entry.name):
                        print(backups.verify(entry.name).id)
                return
            store = Store(primary, UnixAuditSink(AUDIT, RECEIVER_UID), ledger, initialize=initialize)
            if args.action == "backup":
                print(backups.verify(backups.backup(store).id).id)
                return
            backups.upgrade_delivery_schema(store)
            backups.upgrade_discovery_schema(store)
            backups.upgrade_bullet_schema(store)
            run_app(store, backups)
    except SAFE_ERRORS:
        parser.exit(1, "Full Docker operation unavailable. Check the encrypted mounts, local secrets, and app status.\n")


if __name__ == "__main__":
    main()
