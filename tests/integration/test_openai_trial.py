import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest

from app.contracts.types import AppError
from app.docker_demo import Access, approve, receive
from app.openai_trial import ENDPOINT, MODEL, compare, saved_report, trial_access
from app.windows_review import Review, ReviewReport


KEY = b"sk-private-test-key"


@pytest.fixture
def archive(tmp_path):
    old_journal = tmp_path / "usajobs-receipts"
    new_journal = tmp_path / "openai-receipts"

    def call(kind, *message):
        if kind == "openai":
            receive(new_journal, list(message))
        else:
            receive(old_journal, [kind, *message])

    access = Access(tmp_path / "usajobs", "gemini-test", {}, "a" * 64, call, source="usajobs")
    approve(old_journal, access.binding, 1)
    access.ledger.provision()
    run = access.ledger.claim()
    access.ledger.reserve(run, "usajobs")
    access.ledger.finish(run, "usajobs", "succeeded")
    from app.discovery.manual import SearchOptions
    sample = Review().sample_report(SearchOptions())
    report = sample.model_dump()
    report.update(run_id=run, sources=[dict(source="usajobs", last_success=datetime.now(UTC))])
    for card in report["cards"]:
        card["posting"].update(source="usajobs", text="Python and SQL. private listing marker")
        card["support"] = {"status": "unavailable"}
    data = ReviewReport.model_validate(report).model_dump(mode="json")
    with access.ledger.transaction() as state:
        state.append("publish", data)
    return access.ledger.path, old_journal, new_journal, call


@pytest.mark.parametrize("mode,expected", [
    ("success", "supported"), ("refusal", "unavailable"), ("http", "unavailable"),
    ("malformed", "unavailable"), ("bad_evidence", "unavailable"),
])
def test_protected_openai_comparison(tmp_path, archive, mode, expected, caplog):
    path, old_journal, new_journal, call = archive
    before = path.read_bytes(), old_journal.read_bytes()
    report = saved_report(path, call)
    access = trial_access(report, KEY, tmp_path / "trial", call)
    approve(new_journal, access.binding, 1)
    access.ledger.provision()
    requests = []

    async def dispatch(request):
        requests.append(str(request.url))
        assert request.url == ENDPOINT and request.method == "POST"
        assert request.headers["Authorization"] == "Bearer sk-private-test-key"
        assert b"private listing marker" not in request.content and KEY not in request.content
        payload = json.loads(request.content)
        assert payload["model"] == MODEL and payload["max_output_tokens"] == 512
        assert not payload["store"] and "tools" not in payload
        assert payload["text"]["format"]["strict"]
        assert json.loads(payload["input"])["details"] == ["Python", "SQL"]
        if mode == "http":
            return httpx.Response(503, text="private response marker")
        match = {"claim_id": "claim-0", "detail": int(mode == "bad_evidence"), "shared_term": "Python"}
        fit = {"matches": [match], "gaps": [], "unknowns": []}
        part = {"type": "output_text", "text": json.dumps(fit)}
        if mode == "refusal":
            part = {"type": "refusal", "refusal": "private response marker"}
        elif mode == "malformed":
            part = {"type": "output_text", "text": "private response marker"}
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "message", "role": "assistant", "content": [part]}]})

    transport = lambda: httpx.MockTransport(dispatch)
    result = asyncio.run(compare(report, KEY, access, transport))
    assert len(result["results"]) == 2
    assert {item["openai_support"]["status"] for item in result["results"]} == {expected}
    with pytest.raises(AppError, match="conflict"):
        asyncio.run(compare(report, KEY, access, transport))
    assert requests == [ENDPOINT, ENDPOINT]
    assert (path.read_bytes(), old_journal.read_bytes()) == before
    assert "private response marker" not in caplog.text and "private-test-key" not in caplog.text
    assert access.ledger.usage()["remaining"] == {"openai": 0}


def test_saved_run_requires_matching_receipt(archive):
    path, _, _, call = archive
    import sqlite3
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM events WHERE seq=(SELECT max(seq) FROM events)")
    with pytest.raises(AppError):
        saved_report(path, call)


@pytest.mark.parametrize("stale", ["archive", "resume", "receipt"])
def test_ashby_overlay_rejects_stale_results(tmp_path, stale):
    from app.ashby_profile import JORDAN
    from app.openai_trial import ashby_context, ashby_overlay, ashby_candidates
    from app.discovery.manual import SearchOptions

    base = Review().sample_report(SearchOptions())
    source = base.model_dump()
    source.update(run_id="ashby-original", sources=[dict(source="ashby", last_success=datetime.now(UTC))])
    for c in source["cards"]:
        c["posting"].update(source="ashby", title="Senior Product Engineer - Americas",
                            text="Build TypeScript and React workflows. Private board text.")
        c["support"] = {"status": "unevaluated"}
    report = ReviewReport.model_validate(source)
    journal = tmp_path / "ashby-compare-receiver"

    def call(namespace, *message):
        assert namespace == "ashby-openai"
        receive(journal, list(message))

    access = trial_access(report, KEY, tmp_path / "ashby-trial", call, source="ashby")
    approve(journal, access.binding, 1)
    access.ledger.provision()
    run = access.ledger.claim()
    card = ashby_candidates(report)[0]
    changed = ashby_context(report)
    if stale == "archive":
        changed["source_fingerprint"] = "untrusted"
    elif stale == "resume":
        changed["profile_fingerprint"] = "untrusted"
    support = {"status": "supported", "citations": [[JORDAN.claims[0].id,
               [JORDAN.claims[0].evidence[0].id], card.posting.text, "TypeScript"]]}
    with access.ledger.transaction() as state:
        state.append("publish", {"run_id": run, "model": MODEL, "source_run_id": report.run_id,
                                 **changed, "results": [{"listing_id": card.listing_id, "openai_support": support}]})
    if stale == "receipt":
        import sqlite3
        with sqlite3.connect(journal) as db:
            db.execute("DELETE FROM receipts WHERE seq=(SELECT max(seq) FROM receipts)")
    view = ashby_overlay(report, access.ledger.path, call)
    assert view.profile_version == JORDAN.id
    assert all(c.support.status == "local_match" for c in view.cards)
    assert all(c.support.citations for c in view.cards)


@pytest.mark.parametrize("shared_term,display_status", [("TypeScript", "supported"), ("React", "local_match")])
def test_ashby_terra_fits_are_grounded_and_preserve_saved_decisions(tmp_path, shared_term, display_status, caplog):
    from fastapi.testclient import TestClient

    from app.ashby_profile import JORDAN
    from app.discovery.manual import SearchOptions
    from app.main import create_app
    from app.openai_trial import ashby_overlay
    from test_windows_review import login, ORIGIN

    saved_journal = tmp_path / "board-receipts"
    board = Access(tmp_path / "board", None, {}, "b" * 64,
                   lambda *message: receive(saved_journal, list(message)), source="ashby")
    approve(saved_journal, board.binding, 1)
    board.ledger.provision()
    run_id = board.ledger.claim()
    source = Review().sample_report(SearchOptions()).model_dump()
    source.update(run_id=run_id, sources=[dict(source="ashby", last_success=datetime.now(UTC))])
    for index, card in enumerate(source["cards"]):
        title = "Senior Product Engineer - Americas" if index == 2 else f"Product Engineer - Americas {index}"
        card["posting"].update(source="ashby", title=title, text="TypeScript and React. Private board prose.")
        card["support"] = {"status":"unevaluated"}
    report = ReviewReport.model_validate(source)
    with board.ledger.transaction() as state:
        state.append("publish", report.model_dump(mode="json"))
    journal = tmp_path / "ashby-openai-receipts"

    def call(namespace, *message):
        assert namespace == "ashby-openai"
        receive(journal, list(message))

    access = trial_access(report, KEY, tmp_path / "terra-trial", call, source="ashby")
    approve(journal, access.binding, 1)
    access.ledger.provision()
    calls = []

    async def dispatch(request):
        calls.append(request)
        data = json.loads(json.loads(request.content)["input"])
        assert data["details"] == ["TypeScript", "React"]
        assert data["claims"]["jordan-claim-0"] == JORDAN.claims[0].text
        assert b"jordan.park@" not in request.content and b"Private board prose" not in request.content
        match = {"claim_id": JORDAN.claims[0].id, "detail": 0, "shared_term": shared_term}
        fit = {"matches": [match], "gaps": [], "unknowns": []}
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": json.dumps(fit)}]}]})

    result = asyncio.run(compare(report, KEY, access, lambda: httpx.MockTransport(dispatch), source="ashby"))
    assert result["results"][0]["title"] == "Senior Product Engineer - Americas"
    view = ashby_overlay(report, access.ledger.path, call)
    evaluated = {row["listing_id"] for row in result["results"]}
    assert len(evaluated) == 2
    assert all(c.support.status == (display_status if c.listing_id in evaluated else "local_match")
               for c in view.cards)
    if display_status == "local_match":
        assert {item["evidence_rule"] for item in result["results"]} == {"shared_term_missing_from_evidence"}
        assert {item["openai_support"]["status"] for item in result["results"]} == {"unavailable"}
        assert "evidence_rule=shared_term_missing_from_evidence" in caplog.text
        for card in (c for c in view.cards if c.support.status == "local_match"):
            assert {citation[3] for citation in card.support.citations} == {"TypeScript", "React"}
            assert all(citation[2] in card.posting.text for citation in card.support.citations)
        assert not view.shortlist
    assert len(calls) == 2
    assert report.cards[2].support.status == "unevaluated"
    service = Review(board, profile=JORDAN,
                     report_overlay=lambda value: ashby_overlay(value, access.ledger.path, call))
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        assert client.get("/api/profile").json()["profile"]["id"] == JORDAN.id
        row = next(c for c in client.get("/api/shortlist").json()["report"]["cards"]
                   if c["listing_id"] == result["results"][0]["listing_id"])
        assert row["support"]["status"] == display_status
        response = client.put("/api/listings/" + row["listing_id"] + "/status",
                              json={"status": "saved", "expected_revision": 0, "operation_id": "test-save"})
        assert response.status_code == 200
        tracked, = client.get("/api/tracked").json()
        assert tracked["profile_version"] == JORDAN.id
        assert tracked["card"]["support"]["status"] == display_status
        with board.ledger.transaction(read_only=True) as state:
            assert all(c["support"]["status"] == "unevaluated" for c in state.report["cards"])
