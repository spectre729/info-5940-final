"""Windows-only B6 review. The broker owns durable receipts, never HTTP."""
import ctypes
import hashlib
import json
import logging
import os
import re
import ssl
import sys
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Lock
from uuid import uuid4

from app.foundation.restricted_worker import assert_isolated, restricted_child
from app.foundation.review_budget import AUTHORIZATION, LIMITS, Ledger, check, connect
from app.foundation.windows import Receiver, WindowsAccess, dpapi, private_root, unseal

PORT = 8775
MODEL = "gemini-3.8-flash"
MODE = "academic-pinned-v1"
AUDIT_FOLDER = "INFO5940-B6-Audit"
EVENTS = {"session_started", "session_ended", "request_denied", "worker_ready", "ledger_blocked",
          "review_confirmed", "isolated", "access_denied", "verified"}


class Channel:
    """Serialized JSON on an inherited handle, with no pathname or network endpoint."""

    def __init__(self, pipe):
        self.pipe = pipe
        self.lock = Lock()

    def send(self, *args):
        with self.lock:
            self.pipe.send_bytes(json.dumps(args).encode())
            check(self.pipe.poll(5) and self.pipe.recv_bytes(8) == b"ok")

    def receipt(self, seq, head, change):
        self.send("receipt", seq, head, change)


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AcademicAccess(WindowsAccess):
    def __init__(self, root, channel):
        self.channel = channel
        super().__init__(root)

    def receipt(self, seq, head, change):
        self.channel.receipt(seq, head, change)

    def binding(self):
        self.funding()
        return dict(authorization=AUTHORIZATION, limits=LIMITS, mode=MODE, manual_only=True,
                    model=MODEL, bundle=self.fingerprint, port=PORT,
                    certificate=fingerprint(self.root / "localhost.crt"),
                    funding=fingerprint(self.root / "review-adzuna.dpapi"))

    def authorize(self):
        grant = json.loads(unseal(self.grant.read_bytes()))
        now = datetime.now(UTC)
        check(now < datetime.fromisoformat(grant.pop("expires")) <= now + timedelta(hours=24))
        check(grant == self.binding() and fingerprint(self.bundle) == self.fingerprint)
        # The collector independently pins this grant for the lifetime of the authorization.
        self.channel.send("binding", fingerprint(self.grant))

    def provision_once(self):
        check(not self.grant.exists() and not self.ledger.path.exists())
        data = dict(self.binding(), expires=(datetime.now(UTC) + timedelta(hours=24)).isoformat())
        with self.grant.open("xb") as out:
            out.write(dpapi(json.dumps(data).encode()))
            out.flush()
            os.fsync(out.fileno())
        self.channel.send("enroll", fingerprint(self.grant))
        self.ledger.provision()
        self.authorize()
        check(self.ledger.usage()["used"] == 0)


def offline_check(root):
    """Exercise TLS and validate the three configured fields without external I/O."""
    from app.foundation.access import CredentialPurpose
    from app.foundation.windows import KEYS
    access = WindowsAccess(root)
    access.funding()
    fields = json.loads(unseal(access.bundle.read_bytes()))
    for purpose, field in KEYS.items():
        pattern = r"(?:AQ\.)?[A-Za-z0-9_-]{1,256}" if purpose == CredentialPurpose.MODEL_KEY else r"[!-~]{1,512}"
        check(re.fullmatch(pattern, fields[field]))
    cert = root / "localhost.crt"
    decoded = ssl._ssl._test_decode_cert(str(cert))
    check(decoded["subjectAltName"] == (("IP Address", "127.0.0.1"),))
    check(ssl.cert_time_to_seconds(decoded["notBefore"]) <= time.time() <
          ssl.cert_time_to_seconds(decoded["notAfter"]))
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    server_ctx.load_cert_chain(cert, root / "localhost.key",
                               unseal((root / "localhost-pass.dpapi").read_bytes()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(cert))
    cin, cout, sin, sout = (ssl.MemoryBIO() for _ in range(4))
    client = context.wrap_bio(cin, cout, server_hostname="127.0.0.1")
    server = server_ctx.wrap_bio(sin, sout, server_side=True)
    for _ in range(10):
        try:
            client.do_handshake()
            check(client.getpeercert(True) == ssl.PEM_cert_to_DER_cert(cert.read_text()))
            return
        except ssl.SSLWantReadError:
            sin.write(cout.read())
            try:
                server.do_handshake()
            except ssl.SSLWantReadError:
                pass
            cin.write(sout.read())
    check(False)


def run_worker(channel, mode, journal):
    assert_isolated(journal)
    channel.send("audit", "isolated")
    root = Path(os.environ["LOCALAPPDATA"]) / "INFO5940-B6"
    offline_check(root)
    if mode == "verify":
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dummy.db"
            ledger = Ledger(path, channel.receipt, dpapi, unseal)
            ledger.provision()
            before = path.read_bytes()
            run = ledger.claim()
            ledger.reserve(run, "adzuna")
            ledger.finish(run, "adzuna", "failed")
            check(Ledger(path, channel.receipt, dpapi, unseal).usage()["used"] == 1)
            path.write_bytes(before)
            from app.contracts.types import AppError
            try:
                ledger.usage()
            except AppError:
                channel.send("audit", "verified")
                return
            raise RuntimeError("Rollback accepted")
    access = AcademicAccess(root, channel)
    if mode == "extend":
        access.authorize()
        access.ledger.extend_once()
        check(access.ledger.usage()["remaining"] == {"adzuna": 1, "gemini": 2})
        return
    if mode == "provision":
        access.provision_once()
        return

    import httpx
    from app.windows_review import Review, serve

    if mode == "rehearse":
        from test_windows_review import Stub
        from app.foundation.windows import KEYS

        class Rehearsal:
            def authorize(self):
                pass

            def credentials(self):
                return {purpose: b"AQ.dummy-key" for purpose in KEYS}

        tmp = tempfile.TemporaryDirectory()
        trial = Rehearsal()
        trial.ledger = Ledger(Path(tmp.name) / "dummy.db", channel.receipt, dpapi, unseal)
        trial.ledger.provision()
        stub = Stub()
        check(not stub.calls)
        backend = Review(trial, lambda: httpx.MockTransport(stub))
    else:
        check(mode == "open")
        access.authorize()
        access.ledger.usage()
        backend = Review(access)
    backend.security_event = lambda name: channel.send("audit", name)
    logging.getLogger("httpx").disabled = True
    logging.getLogger("httpcore").disabled = True
    password = unseal((root / "localhost-pass.dpapi").read_bytes()).decode("ascii")
    channel.send("audit", "worker_ready")
    serve(backend, root / "localhost.crt", root / "localhost.key", PORT, pinned=True,
          password=password, bootstrap=lambda token: channel.send("bootstrap", token))


def worker():
    from multiprocessing.connection import PipeConnection
    channel = Channel(PipeConnection(int(sys.argv[1])))
    try:
        run_worker(channel, sys.argv[2], Path(sys.argv[3]))
        channel.send("done")
    except Exception as error:
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        channel.send("failure", type(error).__name__, getattr(error, "winerror", None),
                     [f"{Path(f.filename).name}:{f.lineno}" for f in frames[-5:]])
        raise SystemExit(1) from None


def new_receiver(journal):
    receiver = Receiver(journal)
    receiver.provision()
    with closing(connect(journal)) as db, db:
        db.execute("CREATE TABLE binding (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT)")
        db.execute("CREATE TABLE security (id TEXT PRIMARY KEY, event TEXT, severity TEXT, at TEXT, retain_until TEXT)")
    return receiver


def audit(journal, event):
    check(event in EVENTS)
    now = datetime.now(UTC)
    level = "warning" if event.endswith(("denied", "blocked")) else "info"
    with closing(connect(journal)) as db, db:
        db.execute("INSERT INTO security VALUES (?,?,?,?,?)",
                   (uuid4().hex, event, level, now.isoformat(), (now + timedelta(days=90)).isoformat()))


def broker(mode):
    check(os.name == "nt" and ctypes.windll.shell32.IsUserAnAdmin())
    root = private_root()
    offline_check(root)
    directory = Path(os.environ["ProgramData"]) / AUDIT_FOLDER
    check(directory.is_dir() and not directory.is_junction() and not directory.is_symlink())
    rehearsal = mode in ("verify", "rehearse")
    journal = directory / (f"test-{uuid4().hex}.sqlite3" if rehearsal else "receipts.sqlite3")
    access = WindowsAccess(root)
    if mode == "provision":
        check(not access.grant.exists() and not access.ledger.path.exists() and not journal.exists())
    if mode in ("open", "extend"):
        check(access.grant.is_file() and access.ledger.path.is_file() and journal.is_file())
    receiver = Receiver(journal) if mode in ("open", "extend") else new_receiver(journal)
    check(not journal.is_symlink())
    pipe, process = restricted_child(mode, journal)
    kernel = ctypes.windll.kernel32
    verified = False
    started = False
    try:
        if mode in ("open", "rehearse"):
            from threading import Thread
            # Only the trusted launcher holds the other end of this pipe.
            def close_on_exit():
                sys.stdin.readline()
                kernel.TerminateProcess(process, 0)
            Thread(target=close_on_exit, daemon=True).start()
        while True:
            try:
                message = json.loads(pipe.recv_bytes(1024))
            except EOFError:
                if not started:
                    kernel.WaitForSingleObject(process, 2000)
                    status = ctypes.c_ulong()
                    kernel.GetExitCodeProcess(process, ctypes.byref(status))
                    print("Worker exit status:", hex(status.value), file=sys.stderr)
                check(started and mode in ("rehearse", "open"))
                return
            name, *args = message
            if name == "receipt":
                try:
                    if args[2] is not None:
                        check((args[2][0] == "extend") == (mode == "extend"))
                    receiver(*args)
                except Exception:
                    audit(journal, "ledger_blocked")
                    pipe.send_bytes(b"denied")
                    continue
            elif name == "audit":
                audit(journal, args[0])
                if args[0] == "verified":
                    verified = True
            elif name in ("enroll", "binding"):
                check(len(args) == 1 and re.fullmatch("[0-9a-f]{64}", args[0]))
                check(args[0] == fingerprint(access.grant))
                with closing(connect(journal)) as db, db:
                    if name == "enroll":
                        check(mode == "provision")
                        db.execute("INSERT INTO binding VALUES (1,?)", args)
                    else:
                        check(db.execute("SELECT digest FROM binding WHERE id=1").fetchone() == tuple(args))
            elif name == "bootstrap":
                check(not started and mode in ("rehearse", "open") and not sys.stdout.isatty())
                check(len(args) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{40,64}", args[0]))
                started = True
                print(args[0], flush=True)
            elif name == "failure":
                print("Worker stopped:", *args, file=sys.stderr, flush=True)
                raise SystemExit(1)
            elif name == "done":
                check(mode in ("provision", "extend") or mode == "verify" and verified)
                pipe.send_bytes(b"ok")
                print({"verify": "Offline isolation and rollback verified.",
                       "extend": "Second search authorized. First attempt retained.",
                       "provision": "Protected allowance provisioned once."}[mode])
                return
            else:
                raise RuntimeError("Unknown local operation")
            pipe.send_bytes(b"ok")
    finally:
        pipe.close()
        if kernel.WaitForSingleObject(process, 1000) != 0:
            kernel.TerminateProcess(process, 1)
        kernel.CloseHandle(process)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("verify", "rehearse", "provision", "open", "extend"))
    try:
        broker(parser.parse_args().mode)
    except Exception as error:
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        print("Review stopped:", type(error).__name__, getattr(error, "winerror", None),
              [f"{Path(f.filename).name}:{f.lineno}" for f in frames[-5:]], file=sys.stderr)
        raise SystemExit(1) from None
