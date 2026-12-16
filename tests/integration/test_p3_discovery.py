"""P3 independent acceptance replay against the B2 and B4 entry points."""

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from app.contracts.types import UserStatus
from app.discovery.sources import replay_fixture
from app.model_gateway.client import ModelGateway
from app.profile.service import ProfileService, Review, Source
from app.shortlist.decisions import Decisions
from test_foundation_restart import foundation, principal
from test_scan import PID, Trial

CASE = json.loads((Path(__file__).parents[1] / "fixtures/p3_discovery.json").read_text())
EXPECTED = CASE["expected"]


class EvaluationTrial(Trial):
    """Script provider responses and capture what B4 actually sends for matching."""

    async def generate(self, instruction, data):
        if "searches" in instruction:
            return json.dumps({"searches": self.searches}).encode()
        inputs = json.loads(data)
        self.fit_inputs.append(inputs)
        (claim_id,) = inputs["claims"]
        detail = inputs["details"][0]
        matches = []
        if "Python" in detail:
            matches.append({"claim_id": "invented" if self.invalid_fit else claim_id,
                            "detail": 0, "shared_term": "Python"})
        return json.dumps({"matches": matches, "gaps": [0] if "Clearance" in detail else [],
                           "unknowns": ["work authorization"]}).encode()


@pytest.fixture
def evaluation(foundation, principal):
    store, _, _, _ = foundation
    extracted = [{"source": r["source"], "excerpt": r["excerpt"], "fact_key": None}
                 for r in CASE["reviews"]]
    provider = Mock(generate=AsyncMock(return_value=json.dumps({"claims": extracted}).encode()))
    profiles = ProfileService(store, ModelGateway(provider))
    draft = asyncio.run(profiles.propose_profile(
        principal, PID, (Source("text", CASE["resume"].encode()), Source("paste", CASE["paste"])),
    ))
    ids = {p.text: p.id for p in draft.claims}
    reviews = tuple(Review(ids[r["excerpt"]], r["action"], r.get("corrected")) for r in CASE["reviews"])
    profile = profiles.confirm_profile(principal, draft.id, reviews, expected_version=draft.expected_version,
                                       operation_id="p3-confirm")
    trial = EvaluationTrial(store, principal)
    trial.now = datetime.fromisoformat(CASE["clock"])
    trial.fit_inputs = []
    return trial, profile


def test_corrected_profile_rank_citations_and_repeat(evaluation):
    trial, profile = evaluation
    inputs = replay_fixture(json.dumps(CASE["postings"]).encode(), now=trial.now)
    result = trial.run(inputs)
    assert result.status == "succeeded" and result.profile_version == profile.id
    assert [c.text for c in profile.claims] == EXPECTED["confirmed"]
    claim, = profile.claims
    evidence, = claim.evidence
    assert evidence.excerpt == EXPECTED["original_evidence"]
    assert trial.fit_inputs and all(i["claims"] == {claim.id: claim.text} for i in trial.fit_inputs)
    assert [c.posting.source_id for c in result.shortlist] == EXPECTED["shortlist"]
    assert len(result.cards) == len(EXPECTED["freshness"])
    assert {c.posting.source_id: c.freshness for c in result.cards} == EXPECTED["freshness"]
    by_id = {c.posting.source_id: c for c in result.cards}
    assert by_id["weak"].support.status == EXPECTED["weak_support"]
    for card in result.shortlist:
        assert card.support.citations == ((claim.id, (evidence.id,), card.posting.text, "Python"),)
    edge = by_id["edge"]
    assert edge.support.unconfirmed == (EXPECTED["gap_for_edge"],)
    assert EXPECTED["unknown_requirement"] in edge.support.unknowns
    assert edge.posting.eligibility == edge.posting.work_arrangement == "unknown"
    Decisions(trial.store).set_status(trial.user, PID, edge.listing_id, UserStatus.SAVED,
                                      expected_revision=0, operation_id="p3-save-edge")
    repeat = trial.run(inputs)
    assert [c.posting.source_id for c in repeat.shortlist] == EXPECTED["refresh_after_saving_edge"]
    saved, = [c for c in repeat.cards if c.posting.source_id == "edge"]
    assert (saved.listing_id, saved.status, saved.revision) == (edge.listing_id, UserStatus.SAVED, 1)


def test_failure_modes(evaluation):
    trial, _ = evaluation
    first = trial.run()
    assert first.status == "succeeded"
    previous = {s.source: s.last_success for s in first.sources}
    trial.now += timedelta(hours=5)
    trial.errors["adzuna"] = 503
    partial = trial.run()
    sources = {s.source: s for s in partial.sources}
    assert partial.status == "partial"
    assert sources["adzuna"].stale and sources["adzuna"].last_success == previous["adzuna"]
    assert sources["usajobs"].last_success == trial.now
    retained, = [c for c in partial.cards if c.posting.source == "adzuna"]
    assert retained.stale and retained.posting.text == trial.adzuna["description"]
    trial.errors.clear()
    trial.invalid_fit = True
    bad = trial.run()
    expected = EXPECTED["invalid_model_reference"]
    assert bad.status == expected["status"] and list(bad.shortlist) == expected["shortlist"]
    assert len(bad.cards) == 2 and all(c.support.status == expected["support"] for c in bad.cards)
    assert {c.posting.text for c in bad.cards} == {c.posting.text for c in first.cards}
