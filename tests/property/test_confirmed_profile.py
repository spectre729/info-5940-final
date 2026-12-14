"""Seeded profile histories against B1 SQLite and a simple expected-state model."""

import asyncio
import json
import sys
from hashlib import sha256
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import AsyncMock, Mock, patch

import pytest
from hypothesis import example, given, seed, settings, strategies as st

from app.contracts.types import AppError, ErrorCode, OperationId, Principal, PrincipalId, ProfileId
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Listing, Order
from app.profile.service import ProfileService, Review, Source

USER = Principal(PrincipalId("owner"))
PROFILE = ProfileId("profile")


@contextmanager
def sqlite_store():
    # Load B1's real storage and receipt encoder. The Unix collector is never invoked.
    if sys.platform == "win32":
        with patch.dict(sys.modules, {"fcntl": ModuleType("fcntl")}):
            from app.foundation import storage
    else:
        from app.foundation import storage
    with TemporaryDirectory() as root, pytest.MonkeyPatch.context() as patches:
        if sys.platform == "win32":
            patches.setattr(storage, "create_database", lambda path: path.touch(exist_ok=False))
        volume = Mock(root=Path(root))
        deletions = Mock()
        deletions.contains.return_value = False
        audit = Mock()
        store = storage.Store(volume, audit, deletions, initialize=True)
        yield store, lambda: storage.Store(volume, audit, deletions), audit


def draft_for(store, value):
    response = {"claims": [
        {"source": i, "excerpt": text, "fact_key": None}
        for i, text in enumerate((value, "Rejected SQL claim.", "Deferred Java claim."))
    ]}
    model = Mock(generate=AsyncMock(return_value=json.dumps(response).encode()))
    service = ProfileService(store, ModelGateway(model))
    sources = tuple(Source("paste", row["excerpt"]) for row in response["claims"])
    draft = asyncio.run(service.propose_profile(
        USER, PROFILE, sources, preferences=(("location", "Montréal"),),
    ))
    a, b, c = draft.claims
    return service, draft, (Review(a.id, "accept"), Review(b.id, "reject"), Review(c.id, "defer"))


def test_reconcile_same_confirmation_after_lost_receipt():
    with sqlite_store() as (store, reopen, audit):
        service, draft, reviews = draft_for(store, "Built a dashboard.")
        audit.append.side_effect = [AppError(ErrorCode.UNAVAILABLE), None]
        with pytest.raises(AppError, match="unavailable"):
            service.confirm_profile(USER, draft.id, reviews, expected_version=None, operation_id="retry")
        with pytest.raises(AppError, match="not_found"):
            reopen().confirmed_profile(USER, PROFILE)
        saved = service.confirm_profile(USER, draft.id, reviews, expected_version=None, operation_id="retry")
        assert audit.append.call_args_list[0] == audit.append.call_args_list[1]
        assert reopen().confirmed_profile(USER, PROFILE) == saved


def test_fact_key_survives_restart_and_edit():
    with sqlite_store() as (store, reopen, _):
        original = "Graduation: 2026"
        data = {"claims": [
            {"source": i, "excerpt": original, "fact_key": key}
            for i, key in enumerate(("Graduation Year", "graduation  year"))
        ]}
        provider = Mock(generate=AsyncMock(return_value=json.dumps(data).encode()))
        service = ProfileService(store, ModelGateway(provider))
        sources = (Source("text", original.encode()), Source("paste", original))
        new = asyncio.run(service.propose_profile(USER, PROFILE, sources))
        a, b = new.claims
        saved = service.confirm_profile(USER, new.id, (Review(a.id, "accept"), Review(b.id, "accept")),
                                        expected_version=None, operation_id="create")
        service = ProfileService(reopen(), Mock())
        edit = service.edit_profile(USER, PROFILE)
        with pytest.raises(AppError, match="validation"):
            service.confirm_profile(
                USER, edit.id, (Review(a.id, "accept"), Review(b.id, "correct", "Graduation: 2027")),
                expected_version=saved.id, operation_id="contradiction",
            )
        assert reopen().confirmed_profile(USER, PROFILE) == saved
        assert {c.fact_key for c in edit.claims} == {"graduation year"}
        revised = service.confirm_profile(
            USER, edit.id, (Review(a.id, "reject"), Review(b.id, "correct", "Graduation: 2027")),
            expected_version=saved.id, operation_id="resolve",
        )
        claim, = reopen().confirmed_profile(USER, PROFILE).claims
        assert claim == revised.claims[0]
        assert claim.fact_key == "graduation year" and claim.evidence[0].excerpt == original


def test_legacy_b1_snapshot_and_operation_fingerprint():
    with sqlite_store() as (store, reopen, audit):
        old = {"id": "v1", "profile_id": "profile", "preferences": [], "claims": [
            {"id": "year", "text": "Graduation: 2026", "evidence": [
                {"id": "span", "source_ref": "resume", "excerpt": "Graduation: 2026"}
            ]}
        ]}
        data = json.dumps(old, sort_keys=True, separators=(",", ":"))
        with store._connect() as db:
            db.execute("INSERT INTO profiles(id, owner, version, snapshot) VALUES (?, ?, ?, ?)",
                       (PROFILE, USER.id, "v1", data))
        legacy = reopen().confirmed_profile(USER, PROFILE)
        assert legacy.claims[0].fact_key is None and legacy.claims[0].is_resume_bullet is False
        with pytest.raises(AppError, match="validation"):
            Order(claim_ids=["year"]).resolve(legacy, Listing("job", ("Graduate",)))
        with store._connect() as db:
            db.execute("DELETE FROM profiles WHERE id = ?", (PROFILE,))
        audit.append.side_effect = [AppError(ErrorCode.UNAVAILABLE), None]
        with pytest.raises(AppError, match="unavailable"):
            store.confirm_profile(USER, legacy, expected_version=None, operation_id="old")
        with store._connect() as db:
            fingerprint, = db.execute("SELECT fingerprint FROM audit_outbox WHERE operation_id='old'").fetchone()
        expected = json.dumps((None, data), separators=(",", ":")).encode()
        assert fingerprint == sha256(expected).hexdigest()
        assert reopen().confirm_profile(USER, legacy, expected_version=None, operation_id="old") == legacy


def test_arrange_only_original_resume_bullets_after_reopen_and_correction():
    with sqlite_store() as (store, reopen, _):
        lines = ["Built a dashboard.", "Graduation: 2026", "Ordinary text.", "Pasted claim.", "Ran ETL."]
        output = {"claims": [
            {"source": int(i == 3), "excerpt": line, "fact_key": "year" if i == 1 else None}
            for i, line in enumerate(lines)
        ]}
        provider = Mock(generate=AsyncMock(return_value=json.dumps(output).encode()))
        gateway = ModelGateway(provider)
        service = ProfileService(store, gateway)
        resume = f"• {lines[0]}\n- {lines[1]}\n{lines[2]}\n* {lines[4]}"
        draft = asyncio.run(service.propose_profile(USER, PROFILE, (
            Source("text", resume.encode()), Source("paste", "- " + lines[3]),
        )))
        service.confirm_profile(USER, draft.id, tuple(Review(c.id, "accept") for c in draft.claims),
                                expected_version=None, operation_id="create")
        service = ProfileService(reopen(), gateway)
        edit = service.edit_profile(USER, PROFILE)
        edits = tuple(Review(c.id, "accept") for c in edit.claims[:-1])
        service.confirm_profile(USER, edit.id, edits + (Review(edit.claims[-1].id, "correct", "Reviewed ETL."),),
                                expected_version=edit.expected_version, operation_id="edit")
        current = reopen().confirmed_profile(USER, PROFILE)
        original, *others = current.claims
        job = Listing("job", ("Dashboard analyst",))
        provider.generate.return_value = json.dumps({"claim_ids": [original.id]}).encode()
        assert asyncio.run(gateway.arrange(current, job)).claim_ids == (original.id,)
        assert json.loads(provider.generate.call_args.args[1])["claims"] == {original.id: lines[0]}
        for other in others:
            provider.generate.return_value = json.dumps({"claim_ids": [original.id, other.id]}).encode()
            with pytest.raises(AppError, match="validation"):
                asyncio.run(gateway.arrange(current, job))


@st.composite
def claim_text(draw):
    skill = draw(st.sampled_from(["Python", "C++", "SQL", "数据分析", "visualisation", "R"]))
    project = draw(st.sampled_from(["résumé parser", "café dashboard", "地図", "API", "📊 report"]))
    return f"Used {skill} for a {project}."


history = st.lists(st.tuples(st.sampled_from(["edit", "abandon", "restart", "race"]), claim_text()),
                   min_size=1, max_size=6)


@seed(3259)
@settings(max_examples=35, deadline=None, print_blob=True)
@given(original=claim_text(), actions=history)
@example(original="R", actions=[("edit", "é" * 2000), ("restart", "R"), ("race", "Python")])
@example(original="项目", actions=[("abandon", "SQL"), ("edit", "R"), ("restart", "R")])
def test_confirmed_round_trip(original, actions):
    with sqlite_store() as (store, reopen, _):
        service, draft, reviews = draft_for(store, original)
        snapshot = service.confirm_profile(USER, draft.id, reviews, expected_version=None,
                                           operation_id=OperationId("create"))
        expected = original
        first = draft.claims[0]
        assert store.confirmed_profile(USER, PROFILE) == snapshot
        assert [c.id for c in snapshot.claims] == [first.id]
        for i, (action, correction) in enumerate(actions):
            if action == "restart":
                store = reopen()
                service = ProfileService(store, Mock())
            else:
                edit = service.edit_profile(USER, PROFILE)
                if action == "abandon":
                    service.abandon(USER, edit.id)
                else:
                    stale = service.edit_profile(USER, PROFILE) if action == "race" else None
                    change = (Review(first.id, "correct", correction),)
                    before = snapshot.id
                    snapshot = service.confirm_profile(
                        USER, edit.id, change, expected_version=before, operation_id=OperationId(f"edit{i}"),
                    )
                    assert snapshot.id != before
                    expected = correction
                    if stale:
                        with pytest.raises(AppError, match="conflict"):
                            service.confirm_profile(USER, stale.id, change, expected_version=before,
                                                    operation_id=OperationId(f"stale{i}"))
            actual = service.confirmed_profile(USER, PROFILE)
            assert actual == snapshot
            assert actual.preferences == (("location", "Montréal"),)
            claim, = actual.claims
            assert (claim.id, claim.text, claim.evidence) == (first.id, expected, first.evidence)
            assert claim.evidence[0].excerpt == original
            with pytest.raises(AppError, match="forbidden"):
                service.confirmed_profile(Principal(PrincipalId("outsider")), PROFILE)
        assert reopen().confirmed_profile(USER, PROFILE) == snapshot


@seed(3259)
@settings(max_examples=12, deadline=None, print_blob=True)
@given(original=claim_text(), failures=st.integers(min_value=1, max_value=3))
def test_uncertain_audit_retries_publish_one_version(original, failures):
    with sqlite_store() as (store, reopen, audit):
        service, draft, reviews = draft_for(store, original)
        audit.append.side_effect = [AppError(ErrorCode.UNAVAILABLE) for _ in range(failures)] + [None]
        for _ in range(failures):
            with pytest.raises(AppError, match="unavailable"):
                service.confirm_profile(USER, draft.id, reviews, expected_version=None,
                                        operation_id=OperationId("lost"))
            with pytest.raises(AppError, match="not_found"):
                store.confirmed_profile(USER, PROFILE)
        saved = service.confirm_profile(USER, draft.id, reviews, expected_version=None,
                                        operation_id=OperationId("lost"))
        assert all(call == audit.append.call_args for call in audit.append.call_args_list)
        assert audit.append.call_args.args[0].after_version == saved.id
        assert reopen().confirmed_profile(USER, PROFILE) == saved
