"""Manual Windows review with a single explicitly witnessed second-search amendment. Never create or repair a ledger while opening it."""
import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.contracts.types import AppError, ErrorCode

AUTHORIZATION = "yc3259-b6-20261214"
SOURCES = ("adzuna",)
FIT_SLOTS = ("fit-1", "fit-2")
SLOTS = (*SOURCES, *FIT_SLOTS)
LIMITS = {"adzuna": 1, "usajobs": 0, "gemini": len(FIT_SLOTS), "total": len(SLOTS)}
SECOND = "adzuna-2"
CUMULATIVE = {**LIMITS, "adzuna": 2, "total": 4}
EMPTY = "0" * 64


def one_search_limits(source):
    if source in ("ashby", "greenhouse"):
        return {"gemini": 0}
    check(source in ("adzuna", "usajobs"))
    return {**LIMITS, "adzuna": int(source == "adzuna"), "usajobs": int(source == "usajobs")}


def check(condition):
    if not condition:
        raise AppError(ErrorCode.UNAVAILABLE)


def connect(path, *, read_only=False):
    mode = "ro" if read_only else "rw"
    db = sqlite3.connect(Path(path).resolve().as_uri() + f"?mode={mode}", uri=True, timeout=2)
    if not read_only:
        db.execute("PRAGMA synchronous=FULL")
    return db


class Ledger:
    """Every committed event needs a matching independent receipt before dispatch.

    The protected receiver runs separately in deployment. In tests only, inject a
    second local journal. If either write is interrupted the mismatch locks use.
    """

    def __init__(self, path, receipt, seal, unseal, *, authorization=AUTHORIZATION, source="adzuna",
                 request_slots=(), request_limit=None, fit_slots=FIT_SLOTS):
        self.path, self.receipt = Path(path), receipt
        self.seal, self.unseal = seal, unseal
        self.authorization = authorization
        self.source = source
        self.limits = (one_search_limits(source) if source is not None else
                       {"adzuna": 0, "usajobs": 0, "openai": len(fit_slots), "total": len(fit_slots)})
        self.request_slots = ("ashby",) if source == "ashby" else request_slots
        self.request_limit = request_limit
        if request_limit is not None:
            self.limits = {source: request_limit, "gemini": 0, "total": request_limit}
        self.fit_slots = () if self.request_slots else fit_slots

    def provision(self):
        # An operator invokes this explicitly once. Loss of the primary cannot
        # provision another allowance against a receiver that already has history.
        self.path.touch(exist_ok=False)
        with closing(connect(self.path)) as db, db:
            db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, item BLOB NOT NULL)")
        with self.transaction(initial=True) as state:
            state.append("provision", self.authorization)

    @contextmanager
    def transaction(self, *, initial=False, read_only=False):
        check(not (initial and read_only))
        with closing(connect(self.path, read_only=read_only)) as db, db:
            db.execute("BEGIN" if read_only else "BEGIN IMMEDIATE")
            state = State(self, db)
            for seq, blob in db.execute("SELECT seq,item FROM events ORDER BY seq"):
                event = json.loads(self.unseal(blob))
                check(seq == state.seq + 1 and event["prev"] == state.head)
                state.advance(event, blob)
            check(initial == (state.seq == 0))
            self.receipt(state.seq, state.head, None)
            yield state

    def extend_once(self):
        """Operator only. The independent broker must also accept the extension."""
        with self.transaction() as state:
            state.append("extend", dict(previous=state.run, limits=CUMULATIVE))

    def usage(self):
        with self.transaction() as state:
            if self.request_slots:
                remaining = self.remaining_requests(state)
                return dict(limits=self.limits, remaining=None if remaining is None else {self.source: remaining},
                            attempts=state.spent, used=state.board_requests,
                            locked=state.active or remaining == 0, completed=state.report is not None)
            counts = ({self.source: int(state.source_slot not in state.spent)}
                      if self.source is not None else {})
            if self.fit_slots:
                counts["gemini" if self.source is not None else "openai"] = sum(
                    slot not in state.spent for slot in self.fit_slots)
            return dict(limits=CUMULATIVE if state.extended else self.limits,
                        remaining=counts, attempts=state.spent, used=len(state.spent),
                        locked=bool(state.run), completed=state.complete)

    def claim(self):
        with self.transaction() as state:
            if state.active or (state.run and not self.request_slots) or self.remaining_requests(state) == 0:
                raise AppError(ErrorCode.CONFLICT)
            run = uuid4().hex
            state.append("claim", run)
            return run

    def interrupt_board_search(self):
        check(self.request_slots)
        with self.transaction() as state:
            if state.active:
                state.append("interrupt", state.run)

    def remaining_requests(self, state):
        if self.request_limit is not None:
            return self.request_limit - state.board_requests

    def reserve(self, run, slot):
        with self.transaction() as state:
            check(run and state.run == run and not state.complete)
            state.append("reserve", state.slot_for(slot))

    def finish(self, run, slot, result):
        with self.transaction() as state:
            slot = state.slot_for(slot)
            check(state.run == run and state.spent.get(slot) == "uncertain")
            check(result in ("succeeded", "failed") and not state.complete)
            state.append(result, slot)


class State:
    def __init__(self, ledger, db):
        self.ledger, self.db = ledger, db
        self.seq, self.head = 0, EMPTY
        self.run, self.complete = None, False
        self.spent = {}
        self.report = None
        self.published_spent = {}
        self.decisions = {}
        self.saved_cards = {}
        self.board_requests = 0
        self.extended = False
        self.first_run = None

    @property
    def active(self):
        return bool(self.run and not self.complete)

    @property
    def source_slot(self):
        return SECOND if self.extended else self.ledger.source

    def slot_for(self, slot):
        if self.ledger.request_slots:
            check(slot in self.ledger.request_slots)
            return slot
        check(slot in self.ledger.fit_slots or self.ledger.source is not None and slot == self.ledger.source)
        return self.source_slot if slot == self.ledger.source else slot

    def advance(self, event, blob):
        name, data = event["name"], event["data"]
        if name == "provision":
            check(not self.seq and data == self.ledger.authorization)
        elif name == "extend":
            # The first report and all debits remain in the immutable prefix.
            check(self.ledger.authorization == AUTHORIZATION and self.ledger.source == "adzuna")
            check(self.seq == 5 and not self.extended and self.run and self.complete)
            check(data == dict(previous=self.run, limits=CUMULATIVE))
            check(self.spent == {"adzuna": "succeeded"} and not self.decisions)
            check(self.report["status"] == "failed" and self.report["cards"] == [])
            source, = self.report["sources"]
            check(source["source"] == "adzuna" and source["error"] == "validation"
                  and source["rejected_count"] == 3)
            self.first_run, self.extended = self.run, True
            self.run, self.complete, self.report = None, False, None
        elif name == "claim":
            if self.ledger.request_slots:
                check(self.seq >= 1 and not self.active and data != self.run)
                check(self.ledger.remaining_requests(self) != 0)
                self.complete, self.spent = False, {}
            else:
                check(self.seq == (6 if self.extended else 1) and not self.run)
            check(data and data != self.first_run)
            self.run = data
        elif name == "reserve":
            check(self.run and not self.complete and data not in self.spent)
            if self.ledger.request_slots:
                check(data in self.ledger.request_slots and self.ledger.remaining_requests(self) != 0)
                self.board_requests += 1
            else:
                check((self.source_slot is not None and data == self.source_slot) or
                      (data in self.ledger.fit_slots and
                       (self.source_slot is None or self.spent.get(self.source_slot) == "succeeded")))
            self.spent[data] = "uncertain"
        elif name in ("succeeded", "failed"):
            check(self.spent.get(data) == "uncertain" and not self.complete)
            self.spent[data] = name
        elif name == "publish":
            check(self.run and not self.complete and data["run_id"] == self.run)
            self.complete = True
            if not self.ledger.request_slots or data["status"] != "failed" or self.report is None:
                self.report, self.published_spent = data, self.spent.copy()
                if self.ledger.request_slots:
                    for card in data["cards"]:
                        if card["listing_id"] in self.decisions:
                            self.saved_cards[card["listing_id"]] = card
        elif name == "interrupt":
            check(self.ledger.request_slots and self.active and data == self.run)
            self.complete = True
        elif name == "decision":
            check(self.complete or self.ledger.request_slots and self.report is not None)
            if self.ledger.request_slots:
                check(self.report is not None)
                identifier = data["listing_id"]
                card = next((c for c in self.report["cards"] if c["listing_id"] == identifier), None)
                if card is not None:
                    self.saved_cards[identifier] = card
                check(identifier in self.saved_cards)
            self.decisions[data["listing_id"]] = data
        else:
            raise AppError(ErrorCode.UNAVAILABLE)
        self.seq += 1
        self.head = hashlib.sha256(blob).hexdigest()

    def append(self, name, data):
        event = dict(name=name, data=data, prev=self.head, at=datetime.now(UTC).isoformat())
        blob = self.ledger.seal(json.dumps(event).encode())
        self.db.execute("INSERT INTO events VALUES(?,?)", (self.seq + 1, blob))
        previous = self.head
        self.advance(event, blob)
        # Only a digest and an event category leave this store.
        self.ledger.receipt(self.seq - 1, previous, (name, self.head))
