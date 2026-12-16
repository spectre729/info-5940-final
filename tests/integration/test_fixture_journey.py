"""Step 8 synthetic replay. No live provider, mail or credentials."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.bullets.service import BulletService
from app.contracts.types import AppError, UserStatus
from app.discovery.sources import replay_fixture
from app.foundation.storage import Store
from app.shortlist.decisions import Decisions
from test_bullet_review import propose, setup
from test_foundation_restart import foundation, principal, synthetic_profile
from test_scan import FIXTURE, NOW, PID, trial

CASES = json.loads((Path(__file__).parents[1] / "fixtures/t1-v1.json").read_text())
GRAD = CASES["P-02"]
STUDENT = CASES["P-01"]
JOBS = replay_fixture(FIXTURE, now=NOW)


def test_corrected_replay_and_empty_result(trial):
    assert CASES["mode"] == "synthetic replay"
    original = synthetic_profile()
    claim = replace(original.claims[0], text=GRAD["corrected"])
    trial.store.confirm_profile(trial.user, replace(original, id="v2", claims=(claim,)),
                                expected_version="v1", operation_id="correct")
    generate = trial.generate

    async def verify_input(instruction, data):
        assert GRAD["corrected"] in json.loads(data)["claims"]["python"]
        return await generate(instruction, data)

    trial.generate = verify_input
    report = trial.run(JOBS)
    assert [c.freshness for c in report.cards] == ["fresh", "older", "unknown", "unknown"]
    key, span, text, term = GRAD["citation"]
    assert claim.evidence[0].id == span and claim.evidence[0].excerpt == original.claims[0].text
    for card in report.shortlist:
        assert card.support.citations == ((key, (span,), card.posting.text, term),)
    fit = report.shortlist[0].support
    assert fit.unconfirmed == (text,) and fit.unknowns == (GRAD["unknown"],)
    empty = trial.run((JOBS[2],))
    assert len(empty.cards) == 1 and empty.cards[0].support.status == "no_match"
    assert not empty.shortlist and not trial.requests
    trial.mail.send.assert_not_called()


@pytest.mark.parametrize("key,index,term", STUDENT["invalid_matches"])
def test_injected_listing(trial, key, index, term):
    assert STUDENT["instruction"] in JOBS[1].text
    proposal = {"matches": [{"claim_id": key, "detail": index, "shared_term": term}],
                "gaps": [], "unknowns": []}
    trial.generate = AsyncMock(return_value=json.dumps(proposal).encode())
    report = trial.run((JOBS[1],))
    trial.generate.assert_awaited()
    card, = report.cards
    assert card.support.status == "unavailable" and not card.support.citations
    assert not report.shortlist


@pytest.mark.parametrize("statuses", [(UserStatus.SAVED, UserStatus.HIDDEN),
                                      (UserStatus.APPLIED, UserStatus.REJECTED)])
def test_two_identities(trial, statuses):
    a, b = JOBS[:2]
    b = b.model_copy(update={"source_id": None, "url": "https://example.test/intern"})
    rows = (a, a.model_copy(update={"title": "Updated analyst"}), b,
            b.model_copy(update={"title": "DATA   INTERN", "url": "https://EXAMPLE.test/intern/"}))
    first = trial.run(rows)
    assert len(first.cards) == len(first.shortlist) == 2
    expected = {card.listing_id: status for card, status in zip(first.cards, statuses)}
    assert all(c.status is None for c in trial.run(rows).cards)
    for key, status in expected.items():
        Decisions(trial.store).set_status(trial.user, PID, key, status, expected_revision=0,
                                          operation_id=status.value)
    for restart in (False, True):
        if restart:
            trial.store = Store(trial.store.volume, trial.store.audit, trial.store.deletions)
            trial.bind()
        result = trial.run(rows[::-1])
        assert len(result.cards) == 2 and not result.shortlist
        assert {c.listing_id: c.status for c in result.cards} == expected


@pytest.mark.parametrize("ids", STUDENT["invalid_orders"])
def test_invalid_order_preserves_saved(setup, principal, ids):
    service, _, profile = setup
    withdrawn = replace(profile.claims[0], id="withdrawn")
    for version, claims, previous in (("v2", (*profile.claims, withdrawn), "v1"),
                                       ("v3", profile.claims, "v2")):
        current = replace(profile, id=version, claims=claims)
        service.store.confirm_profile(principal, current, expected_version=previous, operation_id=version)
    initial = propose(setup, principal, ["queries"])
    service.decide(principal, initial.id, accept=True)
    with pytest.raises(AppError, match="validation"):
        propose(setup, principal, ids)
    assert service.saved(principal, profile.profile_id, "reporting") == initial.order
    assert service.store.confirmed_profile(principal, profile.profile_id) == current


def test_review_order(setup, principal, foundation):
    service, _, profile = setup
    store, ledger, audit, _ = foundation
    for accept in (False, True):
        preview = propose(setup, principal, GRAD["order"])
        assert preview.bullets == profile.claims[::-1]
        assert service.saved(principal, PID, "reporting") is None
        service.decide(principal, preview.id, accept=accept)
        reopened = BulletService(Store(store.volume, audit, ledger), service.gateway)
        assert reopened.saved(principal, PID, "reporting") == (preview.order if accept else None)
        assert reopened.store.confirmed_profile(principal, PID) == profile
