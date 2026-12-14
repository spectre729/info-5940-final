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


def check(condition):
    if not condition:
        raise AppError(ErrorCode.UNAVAILABLE)


def connect(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True, timeout=2)
    db.execute("PRAGMA synchronous=FULL")
    return db


class Ledger:
    """Every committed event needs a matching independent receipt before dispatch.

    The protected receiver runs separately in deployment. In tests only, inject a
    second local journal. If either write is interrupted the mismatch locks use.
    """

    def __init__(self, path, receipt, seal, unseal):
        self.path, self.receipt = Path(path), receipt
        self.seal, self.unseal = seal, unseal

    def provision(self):
        # An operator invokes this explicitly once. Loss of the primary cannot
        # provision another allowance against a receiver that already has history.
        self.path.touch(exist_ok=False)
        with closing(connect(self.path)) as db, db:
            db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, item BLOB NOT NULL)")
        with self.transaction(initial=True) as state:
            state.append("provision", AUTHORIZATION)

    @contextmanager
    def transaction(self, *, initial=False):
        with closing(connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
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
            counts = {"adzuna": int(state.source_slot not in state.spent)}
            counts["gemini"] = sum(slot not in state.spent for slot in FIT_SLOTS)
            return dict(limits=CUMULATIVE if state.extended else LIMITS,
                        remaining=counts, attempts=state.spent, used=len(state.spent),
                        locked=bool(state.run), completed=state.complete)

    def claim(self):
        with self.transaction() as state:
            if state.run:
                raise AppError(ErrorCode.CONFLICT)
            run = uuid4().hex
            state.append("claim", run)
            return run

    def reserve(self, run, slot):
        with self.transaction() as state:
            check(run and state.run == run and not state.complete and slot in SLOTS)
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
        self.decisions = {}
        self.extended = False
        self.first_run = None

    @property
    def source_slot(self):
        return SECOND if self.extended else "adzuna"

    def slot_for(self, slot):
        check(slot in SLOTS)
        return self.source_slot if slot == "adzuna" else slot

    def advance(self, event, blob):
        name, data = event["name"], event["data"]
        if name == "provision":
            check(not self.seq and data == AUTHORIZATION)
        elif name == "extend":
            # The first report and all debits remain in the immutable prefix.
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
            check(self.seq == (6 if self.extended else 1) and not self.run)
            check(data and data != self.first_run)
            self.run = data
        elif name == "reserve":
            check(self.run and not self.complete and data not in self.spent)
            check(data == self.source_slot or
                  (data in FIT_SLOTS and self.spent.get(self.source_slot) == "succeeded"))
            self.spent[data] = "uncertain"
        elif name in ("succeeded", "failed"):
            check(self.spent.get(data) == "uncertain" and not self.complete)
            self.spent[data] = name
        elif name == "publish":
            check(self.run and not self.complete and data["run_id"] == self.run)
            self.complete, self.report = True, data
        elif name == "decision":
            check(self.complete)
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
