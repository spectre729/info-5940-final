from pathlib import Path
from tempfile import TemporaryDirectory

import hypothesis.strategies as st
from hypothesis import given, settings

from app.contracts.types import AppError
from app.foundation.review_budget import Ledger, SLOTS
from app.foundation.windows import Receiver


@settings(max_examples=20, deadline=None, derandomize=True)
@given(st.lists(st.tuples(st.sampled_from((*SLOTS, "planner", "mail", "usajobs", "fit-usajobs", "fit-3")), st.booleans()), max_size=12))
def test_failed_or_duplicate_requests_never_restore_allowance(actions):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        witness = Receiver(root / "witness")
        witness.provision()
        budget = Ledger(root / "budget", witness, bytes, bytes)
        budget.provision()
        run = budget.claim()
        model = {}
        for slot, success in actions:
            budget = Ledger(root / "budget", witness, bytes, bytes)
            allowed = (slot in SLOTS and slot not in model and
                       (not slot.startswith("fit-") or model.get("adzuna") == "succeeded"))
            try:
                budget.reserve(run, slot)
            except AppError:
                assert not allowed
            else:
                assert allowed
                model[slot] = "succeeded" if success else "failed"
                budget.finish(run, slot, model[slot])
            observed = budget.usage()
            assert observed["attempts"] == model
            assert observed["used"] == len(model) <= 3
            assert sum(observed["remaining"].values()) == 3 - len(model)


@settings(max_examples=35, deadline=None, derandomize=True)
@given(st.integers(min_value=0, max_value=12), st.integers(min_value=0, max_value=10**18))
def test_link_protection_is_independent_of_identity(depth, identifier):
    from datetime import UTC, datetime
    import json
    from app.discovery.sources import _decode
    from app.windows_review import safe_record

    echo = "abcde321" if depth == 0 else "%" + "25" * (depth - 1) + "61bcde321"
    row = dict(title="Analyst", description="Python", id=identifier,
               redirect_url="https://jobs.example.test/path?utm_source=" + echo)
    rows = [row, dict(row, id=str(identifier), redirect_url=None), dict(row, description=echo)]
    page = _decode("adzuna", json.dumps(dict(results=rows)).encode(), datetime.now(UTC),
                   review_safe=lambda p: safe_record(p, {"actual-key": b"abcde321"}))
    a, b = page.postings
    assert a.url is b.url is None and a.listing_id == b.listing_id
    assert page.review.withheld == 2 and page.review.protected == page.rejected_count == 1
    assert echo not in repr(page)
