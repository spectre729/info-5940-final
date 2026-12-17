"""US-12 input contract: replay the B5 fixture through B2 and reopen the B1 store."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

from app.contracts.types import OperationId, Principal, PrincipalId, ProfileId
from app.foundation.access import PrivateVolume
from app.foundation.recovery import DeletionLedger
from app.foundation.storage import Store
from app.model_gateway.client import ModelGateway
from app.profile.service import ProfileService, Review, Source


def test_original_resume_bullets_survive_review_and_restart(tmp_path):
    fixture = json.loads(
        (Path(__file__).parents[1] / "fixtures/bullet_arrangement.json").read_text("utf-8")
    )

    def volume(name):
        root = tmp_path / name
        root.mkdir(mode=0o700)
        return PrivateVolume.open(root, tmp_path / "checkout", lambda _: name)

    primary = volume("primary")
    ledger = DeletionLedger(volume("recovery"), volume("checkpoint"), initialize=True)
    audit = Mock()
    store = Store(primary, audit, ledger, initialize=True)
    source_names = list(fixture["sources"])
    sources = tuple(Source("text", fixture["sources"][key].encode()) for key in source_names)
    claims = fixture["claims"]
    extraction = [
        {"source": source_names.index(c["source"]), "excerpt": c["excerpt"], "fact_key": None}
        for c in claims.values()
    ]
    provider = Mock(generate=AsyncMock(return_value=json.dumps({"claims": extraction}).encode()))
    service = ProfileService(store, ModelGateway(provider))
    user = Principal(PrincipalId("fixture-student"))
    profile_id = ProfileId("b5-fixture")
    draft = asyncio.run(service.propose_profile(user, profile_id, sources))
    by_text = {claim.text: claim for claim in draft.claims}
    decisions = tuple(
        Review(by_text[c["excerpt"]].id, "accept" if c["confirm"] else "reject")
        for c in claims.values()
    )
    confirmed = service.confirm_profile(
        user, draft.id, decisions, expected_version=draft.expected_version,
        operation_id=OperationId("confirm-fixture"),
    )

    reopened = Store(primary, audit, ledger).confirmed_profile(user, profile_id)
    assert reopened == confirmed
    eligible = {claim.id: claim for claim in reopened.claims if claim.is_resume_bullet}
    assert set(eligible) == {by_text[claims[k]["excerpt"]].id for k in ("queries", "dashboard")}
    assert {c.text for c in reopened.claims} == {c["excerpt"] for c in claims.values() if c["confirm"]}
    for case in fixture["proposal_cases"]:
        if case["expected"] != "valid":
            continue
        for alias in case["order"]:
            original = by_text[claims[alias]["excerpt"]]
            bullet = eligible[original.id]
            assert bullet.text == bullet.evidence[0].excerpt == claims[alias]["excerpt"]
            assert bullet.evidence == original.evidence
