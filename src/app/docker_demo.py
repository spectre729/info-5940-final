"""Compose entry point for the fictional candidate and manual live review."""

import hashlib
import json
import logging
import os
import re
import socket
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Thread

from app.contracts.types import AppError
from app.discovery.ashby import AshbyBoard
from app.discovery.greenhouse import GreenhouseBoard
from app.foundation.access import CredentialPurpose
from app.foundation.audit import _listen
from app.foundation.review_budget import FIT_SLOTS, Ledger, check, connect
from app.foundation.windows import KEYS, Receiver
from app.main import create_app
from app.model_gateway.client import Gemini
from app.windows_review import Review

APP_UID = 10001
RECEIVER_UID = 10002
GROUP = 10000
STATE = Path("/var/lib/demo")
JOURNAL = Path("/var/lib/receiver/receipts.sqlite3")
OPENAI_JOURNAL = JOURNAL.with_name("openai-receipts.sqlite3")
ASHBY_OPENAI_JOURNAL = JOURNAL.with_name("ashby-openai-receipts.sqlite3")
REPLAY_OPENAI_JOURNAL = JOURNAL.with_name("replay-openai-receipts.sqlite3")
GREENHOUSE_JOURNAL = JOURNAL.with_name("greenhouse-receipts.sqlite3")
ADZUNA_SEARCH_JOURNAL = JOURNAL.with_name("adzuna-search-receipts.sqlite3")
AUDIT_SOCKET = Path("/run/demo-receiver/receipts.sock")
TOKEN_SOCKET = Path("/run/demo-app/token.sock")
SECRETS = Path("/run/secrets")
ORIGIN = "https://127.0.0.1:8443"
SAFE_ERRORS = (AppError, OSError, sqlite3.Error, ValueError, TypeError, AttributeError)
USAJOBS_KEYS = {
    CredentialPurpose.USAJOBS_KEY: "USAJOBS_API_KEY",
    CredentialPurpose.USAJOBS_USER_AGENT: "USAJOBS_EMAIL",
    CredentialPurpose.MODEL_KEY: "GEMINI_API_KEY",
}


def configured_source():
    source = os.environ.get("DEMO_SOURCE", "adzuna")
    check(source in ("adzuna", "usajobs", "ashby"))
    return source


def ashby_board():
    return AshbyBoard(os.environ.get("DEMO_ASHBY_BOARD", "Ashby"),
                      os.environ.get("DEMO_ASHBY_COMPANY", "Ashby"))

def greenhouse_boards():
    value = os.environ.get("DEMO_GREENHOUSE_BOARDS", "riverai:River AI,coefficient:Coefficient,proton:Proton,ketryx:Ketryx")
    boards = tuple(GreenhouseBoard(*entry.strip().split(":", 1)) for entry in value.split(","))
    check(1 <= len(boards) <= 8 and len({board.slug.casefold() for board in boards}) == len(boards))
    return boards


def adzuna_request_limit():
    limit = int(os.environ.get("DEMO_ADZUNA_MAX_REQUESTS", "3"))
    check(1 <= limit <= 25)
    return limit


def live_config(directory=SECRETS, *, source="adzuna"):
    if source == "ashby":
        board = ashby_board()
        binding = hashlib.sha256(json.dumps([source, board.slug, board.company]).encode()).hexdigest()
        return None, {}, binding
    if source == "greenhouse":
        boards = [(board.slug, board.company) for board in greenhouse_boards()]
        return None, {}, hashlib.sha256(json.dumps([source, boards]).encode()).hexdigest()
    search_only = source == "adzuna-search"
    model = None if search_only else os.environ.get("DEMO_GEMINI_MODEL", "")
    if not search_only:
        Gemini(model, lambda: b"")  # Validate the identifier without contacting Gemini.
    credentials = {}
    for purpose, name in (USAJOBS_KEYS if source == "usajobs" else KEYS).items():
        if search_only and purpose == CredentialPurpose.MODEL_KEY:
            continue
        with (directory / name.lower()).open("rb") as file:
            value = file.read(514).rstrip(b"\r\n")
        pattern = rb"(?:AQ\.)?[A-Za-z0-9_-]{1,256}" if purpose == CredentialPurpose.MODEL_KEY else rb"[!-~]{1,512}"
        check(bool(re.fullmatch(pattern, value)))
        credentials[purpose] = value
    material = [model, {name.value: value.decode("ascii") for name, value in credentials.items()}]
    # Preserve the original Adzuna enrollment format. New sources are explicitly scoped.
    if source != "adzuna":
        material.insert(0, source)
    if search_only:
        material.append(adzuna_request_limit())
    binding = hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()
    return model, credentials, binding


def receive(journal, message, *, public_board=False, repeat=False):
    """Accept a digest chain or check the operator-pinned allowance."""
    kind, *args = message
    if kind == "authorize":
        binding, = args
        authorize(journal, binding, public_board=public_board)
    elif kind == "receipt":
        binding, seq, head, change = args
        check(type(seq) is int and seq >= 0 and bool(re.fullmatch("[a-f0-9]{64}", head)))
        if change is not None:
            name, _ = change
            check(name != "extend")
            if name in ("provision", "claim", "reserve", "interrupt"):
                authorize(journal, binding, public_board=public_board)
        Receiver(journal)(seq, head, change, allow_interrupt=public_board or repeat)
    else:
        check(False)


def authorize(journal, binding, *, public_board=False):
    with closing(connect(journal)) as db:
        row = db.execute("SELECT binding, expires FROM allowance WHERE id = 1").fetchone()
    check(row is not None and row[0] == binding
          and (public_board or datetime.now(UTC) < datetime.fromisoformat(row[1])))


def approve(journal, binding, hours):
    """Only the receiver's operator can create the allowance and journal."""
    check(bool(re.fullmatch("[a-f0-9]{64}", binding)) and 1 <= hours <= 24)
    receiver = Receiver(journal)
    receiver.provision()
    expires = datetime.now(UTC) + timedelta(hours=hours)
    with closing(connect(journal)) as db, db:
        db.execute("CREATE TABLE allowance (id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT, expires TEXT)")
        db.execute("INSERT INTO allowance VALUES (1, ?, ?)", (binding, expires.isoformat()))


def receiver_server(journal, *, public_board=False, additional=False):
    routes = {"openai": (OPENAI_JOURNAL, False, False),
              "ashby-openai": (ASHBY_OPENAI_JOURNAL, False, False)}
    if additional:
        routes.update(greenhouse=(GREENHOUSE_JOURNAL, True, True))
    if os.environ.get("DEMO_ADZUNA_SEARCH") == "1":
        routes["adzuna-search"] = (ADZUNA_SEARCH_JOURNAL, False, True)
    if os.environ.get("DEMO_REPLAY_OPENAI") == "1":
        routes["replay-openai"] = (REPLAY_OPENAI_JOURNAL, False, False)
    with _listen(AUDIT_SOCKET, GROUP) as listener:
        while True:
            peer, _ = listener.accept()
            with peer:
                try:
                    peer.settimeout(2)
                    with peer.makefile("rb") as incoming:
                        message = json.loads(incoming.readline(512))
                    if message and message[0] in routes:
                        path, public, repeat = routes[message[0]]
                        receive(path, message[1:], public_board=public, repeat=repeat)
                    else:
                        receive(journal, message, public_board=public_board)
                    peer.sendall(b"ok")
                except (*SAFE_ERRORS, IndexError):
                    continue


def receiver_call(*message):
    try:
        check(AUDIT_SOCKET.parent.stat().st_uid == RECEIVER_UID
              and AUDIT_SOCKET.parent.stat().st_mode & 0o022 == 0
              and AUDIT_SOCKET.is_socket() and AUDIT_SOCKET.stat().st_uid == RECEIVER_UID
              and not AUDIT_SOCKET.stat().st_mode & 0o007)
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(2)
            peer.connect(str(AUDIT_SOCKET))
            peer.sendall(json.dumps(message).encode() + b"\n")
            with peer.makefile("rb") as stream:
                check(stream.read(3) == b"ok")
    except OSError:
        check(False)


class Access:
    def __init__(self, path, model, credentials, binding, call=receiver_call, *, source="adzuna", board=None,
                 boards=(), request_limit=None, fit_slots=FIT_SLOTS):
        self.model, self._credentials, self.binding, self.call = model, credentials, binding, call
        # Only fictional claims and public listings can enter this demo store.
        # The independent receipt chain authenticates the exact event bytes.
        slots = tuple(board.slug.casefold() for board in boards) or (("adzuna",) if request_limit else ())
        self.ledger = Ledger(path, self.receipt, bytes, bytes, authorization=f"docker-{binding}", source=source,
                             request_slots=slots, request_limit=request_limit, fit_slots=fit_slots)
        self.board = board
        self.boards = boards

    def authorize(self):
        self.call("authorize", self.binding)

    def credentials(self):
        self.authorize()
        return self._credentials

    def receipt(self, seq, head, change):
        self.call("receipt", self.binding, seq, head, change)


def access_from_secrets(source):
    filename = "usage.sqlite3" if source == "adzuna" else f"{source}-usage.sqlite3"
    board = ashby_board() if source == "ashby" else None
    boards = greenhouse_boards() if source == "greenhouse" else ()
    namespaced = source in ("greenhouse", "adzuna-search")
    call = (lambda *message: receiver_call(source, *message)) if namespaced else receiver_call
    limit = adzuna_request_limit() if source == "adzuna-search" else None
    return Access(STATE / filename, *live_config(source=source), call=call,
                  source="adzuna" if limit else source, board=board, boards=boards, request_limit=limit)


def live_review(source):
    from app.ashby_profile import JORDAN
    from app.openai_trial import ashby_overlay, local_overlay
    local = source in ("greenhouse", "adzuna-search") or (
        source == "ashby" and os.environ.get("DEMO_ASHBY_INSIGHTS") == "1")
    options = {"session_profiles": True}
    if local:
        options.update(profile=JORDAN, local_matches=True,
                       report_overlay=ashby_overlay if source == "ashby" else local_overlay)
    blockers = ["Enroll this source and verify its Docker receiver to enable Live Search."]
    if os.environ.get("DEMO_LIVE") == "1":
        try:
            access = access_from_secrets(source)
            if access.ledger.path.is_file():
                return Review(access, model=access.model, blockers=blockers, **options)
        except SAFE_ERRORS:
            pass
    return Review(source="adzuna" if source == "adzuna-search" else source,
                  readiness={"blockers": blockers}, **options)


def configure_replay_live(backend):
    from app.model_gateway.demo_replay import LISTING, LIVE_PROFILE
    from app.openai_trial import MODEL, replay_trial, run_replay_trial

    backend.model_replay.live_model = MODEL
    try:
        access, key = replay_trial(LIVE_PROFILE, LISTING)
    except SAFE_ERRORS:
        return

    def ready():
        try:
            access.authorize()
            return not access.ledger.usage()["locked"]
        except SAFE_ERRORS:
            return False

    backend.model_replay.live_ready = ready
    backend.model_replay.live_fit = lambda connected: run_replay_trial(access, key, connected)


def serve_token(listener, sessions):
    while True:
        peer, _ = listener.accept()
        with peer:
            try:
                peer.sendall(sessions.issue_bootstrap().encode("ascii"))
            except OSError:
                continue


def serve(source):
    import uvicorn

    backend = live_review(source)
    if source == "ashby" and os.environ.get("DEMO_GREENHOUSE") == "1":
        greenhouse = live_review("greenhouse")
        if greenhouse.access:
            greenhouse.alternatives["ashby"] = backend
            backend = greenhouse
        else:
            backend.alternatives["greenhouse"] = greenhouse
    if source == "ashby" and os.environ.get("DEMO_ADZUNA_SEARCH") == "1":
        backend.alternatives["adzuna"] = live_review("adzuna-search")
    if os.environ.get("DEMO_REPLAY_OPENAI") == "1":
        configure_replay_live(backend)
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).disabled = True
    app = create_app(backend, origin=ORIGIN)
    config = uvicorn.Config(app, host="0.0.0.0", port=8443, workers=1, proxy_headers=False,
                            access_log=False, ssl_certfile=str(SECRETS / "tls_cert"),
                            ssl_keyfile=str(SECRETS / "tls_key"))
    config.load()
    from ssl import TLSVersion
    config.ssl.minimum_version = TLSVersion.TLSv1_2

    with _listen(TOKEN_SOCKET, GROUP) as listener:
        # The socket lives in the app's private tmpfs and is never published.
        Thread(target=serve_token, args=(listener, backend.sessions), daemon=True).start()
        uvicorn.Server(config).run()


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "receiver", "binding", "approve", "approve-openai",
                                           "approve-ashby-openai", "provision", "token"))
    parser.add_argument("--binding")
    parser.add_argument("--hours", type=int, default=1)
    parser.add_argument("--source", choices=("greenhouse", "adzuna-search", "replay-openai"))
    args = parser.parse_args()
    try:
        os.umask(0o077)
        approvals = {"approve": None, "approve-openai": OPENAI_JOURNAL,
                     "approve-ashby-openai": ASHBY_OPENAI_JOURNAL}
        uid = RECEIVER_UID if args.action == "receiver" or args.action in approvals else APP_UID
        check(os.geteuid() == uid)
        source = configured_source()
        journal = JOURNAL if source == "adzuna" else JOURNAL.with_name(f"{source}-receipts.sqlite3")
        if args.source:
            flag, journal = {
                "greenhouse": ("DEMO_GREENHOUSE", GREENHOUSE_JOURNAL),
                "adzuna-search": ("DEMO_ADZUNA_SEARCH", ADZUNA_SEARCH_JOURNAL),
                "replay-openai": ("DEMO_REPLAY_OPENAI", REPLAY_OPENAI_JOURNAL),
            }[args.source]
            check(args.action in ("approve", "binding", "provision") and os.environ.get(flag) == "1")
            check(source == "ashby" or args.source == "replay-openai")
            source = args.source
        if source == "replay-openai" and args.action != "approve":
            from app.model_gateway.demo_replay import LISTING, LIVE_PROFILE
            from app.openai_trial import replay_trial
            access, _ = replay_trial(LIVE_PROFILE, LISTING)
            if args.action == "binding":
                print(access.binding)
            else:
                access.authorize()
                access.ledger.provision()
                print("Live model demo allowance provisioned.")
            return
        if args.action == "serve":
            serve(source)
        elif args.action == "receiver":
            receiver_server(journal, public_board=source == "ashby",
                            additional=source == "ashby" and os.environ.get("DEMO_GREENHOUSE") == "1")
        elif args.action == "binding":
            print(live_config(source=source)[2])
        elif args.action in approvals:
            approve(approvals[args.action] or journal, args.binding or "", args.hours)
            print("One Docker demo allowance recorded.")
        elif args.action == "provision":
            access = access_from_secrets(source)
            access.authorize()
            access.ledger.provision()
            print("Usage ledger provisioned. Restart the app to enable the live review.")
        elif args.action == "token":
            with socket.socket(socket.AF_UNIX) as peer:
                peer.settimeout(2)
                peer.connect(str(TOKEN_SOCKET))
                with peer.makefile("rb") as source:
                    print(source.read(128).decode("ascii"))
    except SAFE_ERRORS:
        parser.exit(1, f"Docker demo {args.action} unavailable. Check the runtime setup.\n")


if __name__ == "__main__":
    main()
