from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3

import pytest

from app.contracts.types import AppError
from app.foundation.review_budget import Ledger, SLOTS
from app.foundation.windows import Receiver


def make(path):
    receiver = Receiver(path / "protected")
    receiver.provision()
    ledger = Ledger(path / "local", receiver, bytes, bytes)
    ledger.provision()
    return ledger


def test_competing_claims_and_slots(tmp_path):
    ledger = make(tmp_path)

    def invoke(fn):
        try:
            return fn() or True
        except AppError:
            return False

    with ThreadPoolExecutor(max_workers=5) as pool:
        runs = [r for r in pool.map(invoke, [ledger.claim] * 5) if r]
        assert len(runs) == 1
        for slot in SLOTS:
            assert sum(pool.map(invoke, [lambda: ledger.reserve(runs[0], slot)] * 5)) == 1
            ledger.finish(runs[0], slot, "succeeded")
    assert ledger.usage()["used"] == 3
    with pytest.raises(FileExistsError):
        ledger.provision()


def test_interrupted_reservation_and_rollback(tmp_path):
    first = make(tmp_path)
    old = first.path.read_bytes()
    run = first.claim()
    first.reserve(run, "adzuna")
    reopened = Ledger(first.path, first.receipt, bytes, bytes)
    assert reopened.usage()["attempts"] == {"adzuna": "uncertain"}
    with pytest.raises(AppError):
        reopened.claim()
    first.path.write_bytes(old)
    with pytest.raises(AppError):
        reopened.usage()
    first.path.unlink()
    with pytest.raises(sqlite3.Error):
        reopened.claim()
    with pytest.raises(AppError):
        reopened.provision()


def test_missing_receipt_or_tampering_blocks_use(tmp_path):
    ledger = make(tmp_path)
    with sqlite3.connect(ledger.path) as db:
        db.execute("DELETE FROM events")
    with pytest.raises(AppError):
        ledger.claim()


def test_interrupted_commit_does_not_authorize_io(tmp_path):
    ledger = make(tmp_path)
    receiver = ledger.receipt

    def fail(seq, head, change):
        receiver(seq, head, change)
        if change:
            raise OSError

    ledger.receipt = fail
    with pytest.raises(OSError):
        ledger.claim()
    ledger.receipt = receiver
    with pytest.raises(AppError):
        ledger.claim()


def test_corrupt_or_missing_witness_never_reopens(tmp_path):
    ledger = make(tmp_path)
    run = ledger.claim()
    ledger.reserve(run, "adzuna")
    ledger.finish(run, "adzuna", "succeeded")
    for invalid in ("usajobs", "fit-usajobs", "fit-3", "adzuna"):
        with pytest.raises(AppError):
            ledger.reserve(run, invalid)
    with closing(sqlite3.connect(ledger.receipt.path)) as db, db:
        db.execute("UPDATE receipts SET digest = 'incorrect' WHERE seq = (SELECT max(seq) FROM receipts)")
    with pytest.raises(AppError):
        ledger.reserve(run, "fit-1")
    ledger.receipt.path.unlink()
    with pytest.raises(sqlite3.Error):
        ledger.usage()


def first_skips(ledger, skipped=3):
    run = ledger.claim()
    ledger.reserve(run, "adzuna")
    ledger.finish(run, "adzuna", "succeeded")
    with ledger.transaction() as state:
        state.append("publish", dict(run_id=run, status="failed", cards=[], sources=[
            dict(source="adzuna", error="validation", rejected_count=skipped)]))
    return run


def test_explicit_extension_races_and_interrupted_second_request(tmp_path):
    ledger = make(tmp_path)
    with pytest.raises(AppError):
        ledger.extend_once()
    first = first_skips(ledger)
    old = ledger.path.read_bytes()

    def compete(fn):
        try:
            return fn() or True
        except AppError:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(compete, [ledger.extend_once] * 4)) == 1
        second, = [r for r in pool.map(compete, [ledger.claim] * 4) if r]
        for run, slot in [(first, "adzuna"), (second, "fit-1"), (second, "adzuna-2"),
                          (second, "usajobs")]:
            with pytest.raises(AppError):
                ledger.reserve(run, slot)
        assert sum(pool.map(compete, [lambda: ledger.reserve(second, "adzuna")] * 4)) == 1
    again = Ledger(ledger.path, ledger.receipt, bytes, bytes)
    assert again.usage()["attempts"] == {"adzuna": "succeeded", "adzuna-2": "uncertain"}
    assert again.usage()["locked"]
    for slot in SLOTS:
        with pytest.raises(AppError):
            again.reserve(second, slot)
    with pytest.raises(AppError):
        again.extend_once()
    ledger.path.write_bytes(old)
    with pytest.raises(AppError):
        again.extend_once()


def test_no_extension_for_other_reports(tmp_path):
    ledger = make(tmp_path)
    first_skips(ledger, skipped=2)
    with pytest.raises(AppError):
        ledger.extend_once()
    assert ledger.usage()["locked"] and ledger.usage()["limits"]["total"] == 3
