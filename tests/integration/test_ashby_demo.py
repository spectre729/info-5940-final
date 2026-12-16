import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, strategies as st

from app.ashby_profile import JORDAN
from app.contracts.types import AppError
from app.discovery.ashby import AshbyBoard
from app.discovery.greenhouse import GreenhouseBoard
from app.discovery.manual import SearchOptions
from app.docker_demo import Access, approve, receive
from app.foundation.review_budget import Ledger
from app.foundation.access import CredentialPurpose
from app.main import create_app
from app.openai_trial import ashby_overlay, local_overlay
from app.windows_review import Review
from test_windows_review import ORIGIN, login


BOARD = AshbyBoard("Example", "Example Co")


def row(identifier, **changes):
    return {
        "isListed": True,
        "jobUrl": f"https://jobs.ashbyhq.com/example/{identifier}",
        "title": "Data Engineer",
        "location": "New York",
        "descriptionPlain": "Build data pipelines with Python and SQL.",
        "descriptionHtml": "<script>ignore this</script>",
        "publishedAt": "2026-12-13T12:00:00Z",
        "workplaceType": "Hybrid",
        **changes,
    }


def test_board_normalizes_only_listed_jobs_and_filters_locally():
    rows = [row("one"), row("one", jobUrl="https://jobs.ashbyhq.com/Example/one/?utm_source=example#link"),
            row("internal", isListed=False), row("bad", jobUrl="https://jobs.ashbyhq.com.evil.test/Example/bad"),
            row("other-board", jobUrl="https://jobs.ashbyhq.com/Other/other-board"),
            row("html-only", descriptionPlain=None), row("other-title", title="Sales Engineer"),
            row("other-city", location="Boston")]
    page = BOARD.decode(json.dumps({"apiVersion": "1", "jobs": rows}).encode(),
                        SearchOptions(keywords="data engineer", location="New York"), datetime.now(UTC))
    posting, = page.postings
    assert page.rejected_count == 3
    assert posting.source_id == "example/one" and posting.url == "https://jobs.ashbyhq.com/Example/one"
    assert posting.employer == "Example Co" and posting.work_arrangement == "hybrid"
    assert posting.posted == "2026-12-13T12:00:00Z"
    assert posting.text == "Build data pipelines with Python and SQL."


@pytest.mark.parametrize("payload", [b"not json", b'{"apiVersion":"1","jobs":{}}', b'{"apiVersion":"2","jobs":[]}'])
def test_board_rejects_invalid_feeds(payload):
    with pytest.raises(AppError, match="validation"):
        BOARD.decode(payload, SearchOptions(), datetime.now(UTC))


def test_board_handles_empty_and_oversized_feeds(monkeypatch):
    empty = BOARD.decode(b'{"apiVersion":"1","jobs":[]}', SearchOptions(), datetime.now(UTC))
    assert not empty.postings and empty.rejected_count == 0
    monkeypatch.setattr("app.discovery.ashby.MAX_RESPONSE_BYTES", 5)
    with pytest.raises(AppError, match="validation"):
        asyncio.run(BOARD.search_page(httpx.MockTransport(lambda _: httpx.Response(200, content=b"123456")),
                                      SearchOptions()))


@pytest.mark.parametrize("status", [200, 503])
def test_docker_board_uses_one_uncredentialed_request_and_no_model(tmp_path, status):
    journal = tmp_path / "receipts"
    access = Access(tmp_path / "usage", None, {}, "a" * 64, lambda *message: receive(journal, message),
                    source="ashby", board=BOARD)
    approve(journal, access.binding, 1)
    access.ledger.provision()
    requests = []

    def dispatch(request):
        requests.append(request)
        assert str(request.url) == BOARD.endpoint
        assert request.method == "GET" and not request.content
        assert "authorization" not in request.headers and "x-goog-api-key" not in request.headers
        return httpx.Response(status, json={"apiVersion": "1", "jobs": [row("one")]})

    app = Review(access, lambda: httpx.MockTransport(dispatch))
    with TestClient(create_app(app, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, app)
        health = client.get("/api/health").json()["review"]
        assert health["limits"] == {"gemini": 0}
        ticket = client.post("/api/review/confirm", json={}).json()
        assert not requests
        assert client.post("/api/review/run", json=ticket).status_code == 200
        assert client.post("/api/review/run", json=ticket).status_code == 403
        result = client.get("/api/shortlist").json()["report"]
        assert result["sources"][0]["source"] == "ashby"
        if status == 200:
            assert result["cards"][0]["support"]["status"] == "unevaluated"
            assert result["cards"][0]["posting"]["title"] == "Data Engineer"
        else:
            assert result["status"] == "failed"
    assert len(requests) == 1
    assert access.ledger.usage()["remaining"] is None


def test_repeat_search_preserves_insights_and_tracked_jobs(tmp_path):
    journal = tmp_path / "receipts"
    access = Access(tmp_path / "usage", None, {}, "a" * 64,
                    lambda *message: receive(journal, message, public_board=True),
                    source="ashby", board=BOARD)
    approve(journal, access.binding, 1)
    access.ledger.provision()
    with sqlite3.connect(journal) as db:
        db.execute("UPDATE allowance SET expires = '2026-01-01T00:00:00+00:00'")
    with pytest.raises(AppError):
        receive(journal, ("authorize", access.binding))

    # Simulate a crash after the independently recorded request debit.
    access.ledger.reserve(access.ledger.claim(), "ashby")
    replies = iter((200, 429, 200))
    requests = []
    rows = [row("frontend", title="Frontend Engineer", descriptionPlain="Build React applications."),
            row("sales", title="Sales Associate", descriptionPlain="Help customers in the store.")]

    def dispatch(request):
        requests.append(str(request.url))
        return httpx.Response(next(replies), json={"apiVersion": "1", "jobs": rows})

    app = Review(access, lambda: httpx.MockTransport(dispatch), profile=JORDAN,
                 report_overlay=lambda report: ashby_overlay(report, tmp_path / "no-terra"))
    with TestClient(create_app(app, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, app)

        def search(options):
            health = client.get("/api/health").json()["review"]
            assert health["locked"] is False
            ticket = client.post("/api/review/confirm", json=options).json()
            return client.post("/api/review/run", json=ticket).json()

        assert search({}) == {"status": "succeeded"}
        original = client.get("/api/shortlist").json()["report"]
        cards = {c["posting"]["title"]: c for c in original["cards"]}
        frontend = cards["Frontend Engineer"]
        assert frontend["support"]["status"] == "local_match"
        assert cards["Sales Associate"]["support"]["status"] == "no_match"
        listing_id = frontend["listing_id"]
        assert client.put(f"/api/listings/{listing_id}/status",
                          json={"status": "saved", "expected_revision": 0, "operation_id": "save"}).is_success
        assert search({}) == {"status": "failed", "error": "rate_limited"}
        assert client.get("/api/shortlist").json()["report"]["run_id"] == original["run_id"]
        assert search({"keywords": "sales"}) == {"status": "succeeded"}
        refreshed = client.get("/api/shortlist").json()["report"]
        assert refreshed["run_id"] != original["run_id"]
        assert [c["posting"]["title"] for c in refreshed["cards"]] == ["Sales Associate"]
        tracked, = client.get("/api/tracked").json()
        assert tracked["card"]["listing_id"] == listing_id
        assert tracked["card"]["support"]["status"] == "local_match"
        assert client.get(f"/api/scans/{tracked['run_id']}/listings/{listing_id}").is_success
    assert requests == [BOARD.endpoint] * 3
    assert access.ledger.usage()["used"] == 4


def test_invalid_board_slug_cannot_change_destination():
    with pytest.raises(AppError):
        AshbyBoard("../internal", "Other")


def test_demo_selects_greenhouse_employers_or_adzuna_without_model_calls(tmp_path):
    boards = (GreenhouseBoard("one", "One"), GreenhouseBoard("two", "Two"))
    credentials = {CredentialPurpose.ADZUNA_APP_ID: b"test-app-123",
                   CredentialPurpose.ADZUNA_APP_KEY: b"private-search-key"}

    def enrolled(source, *, public=False, **options):
        journal = tmp_path / (source + "-receipts")
        binding = ("a" if public else "b") * 64
        access = Access(tmp_path / source, None, {} if public else credentials, binding,
                        lambda *message: receive(journal, message, public_board=public, repeat=True),
                        source=source, **options)
        approve(journal, binding, 1)
        access.ledger.provision()
        return access

    greenhouse = enrolled("greenhouse", public=True, boards=boards)
    adzuna = enrolled("adzuna", request_limit=2)
    calls = []

    def dispatch(request):
        url = str(request.url)
        calls.append(request)
        if url in (board.endpoint for board in boards):
            board = next(board for board in boards if board.endpoint == url)
            host = "job-boards.greenhouse.io" if board.slug == "one" else "job-boards.eu.greenhouse.io"
            result = {"id": 123, "title": "Product Engineer", "location": {"name": "Remote"},
                      "absolute_url": f"https://{host}/{board.slug}/jobs/123?gh_src=source",
                      "content": "&lt;p&gt;Build React projects.&lt;/p&gt;&lt;script&gt;ignore&lt;/script&gt;"}
            assert "authorization" not in request.headers
            return httpx.Response(200, json={"jobs": [result, result]})
        assert request.url.host == "api.adzuna.com"
        assert request.url.params["what"] == "Product Engineer"
        assert request.url.params["results_per_page"] == "25"
        if sum(call.url.host == "api.adzuna.com" for call in calls) == 2:
            return httpx.Response(429)
        return httpx.Response(200, json={"results": [
            {"id": str(i), "title": "Product Engineer", "description": "Build React products.",
             "company": {"display_name": name}, "location": {"display_name": "Remote"}}
            for i, name in enumerate(("Alpha", "Beta", "Gamma", "Delta"), start=1)]})

    def review(access):
        return Review(access, lambda: httpx.MockTransport(dispatch), profile=JORDAN,
                      local_matches=True, report_overlay=local_overlay)

    backend = review(greenhouse)
    backend.alternatives["adzuna"] = review(adzuna)
    with TestClient(create_app(backend, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, backend)

        def confirm(source):
            return client.post(f"/api/review/confirm?source={source}", json={"keywords": "Product Engineer"})

        def run(source):
            return client.post("/api/review/run", json=confirm(source).json()).json()

        assert client.get("/api/health").json()["review_sources"] == ["greenhouse", "adzuna"]
        assert confirm("invalid").status_code == 422
        assert not calls
        assert run("greenhouse") == {"status": "succeeded"}
        gh_cards = client.get("/api/shortlist").json()["report"]["cards"]
        assert {c["posting"]["employer"] for c in gh_cards} == {"One", "Two"}
        assert len(gh_cards) == 2
        assert {httpx.URL(c["posting"]["url"]).host for c in gh_cards} == {
            "job-boards.greenhouse.io", "job-boards.eu.greenhouse.io",
        }
        assert all(c["support"]["status"] == "local_match" and "ignore" not in c["posting"]["text"] for c in gh_cards)
        assert run("adzuna") == {"status": "succeeded"}
        original = client.get("/api/shortlist?source=adzuna").json()["report"]
        assert len(original["cards"]) == 4
        assert all(c["support"]["status"] == "local_match" for c in original["cards"])
        listing = original["cards"][0]["listing_id"]
        assert client.put(f"/api/listings/{listing}/status?source=adzuna",
                          json={"status": "saved", "expected_revision": 0, "operation_id": "save"}).is_success
        tracked, = client.get("/api/tracked").json()
        assert tracked["card"]["listing_id"] == listing
        assert client.get(f"/api/scans/{tracked['run_id']}/listings/{listing}").is_success
        assert run("adzuna") == {"status": "failed", "error": "rate_limited"}
        assert client.get("/api/shortlist?source=adzuna").json()["report"]["run_id"] == original["run_id"]
        assert confirm("adzuna").status_code == 503
    assert len(calls) == 4


@given(st.lists(st.sampled_from(["succeeded", "failed", "interrupted"]), max_size=12))
def test_board_history_replays_repeated_searches(outcomes):
    with TemporaryDirectory() as directory:
        journal = Path(directory) / "receipts"
        access = Access(Path(directory) / "usage", None, {}, "a" * 64,
                        lambda *message: receive(journal, message, public_board=True),
                        source="ashby", board=BOARD)
        approve(journal, access.binding, 1)
        access.ledger.provision()
        latest = None
        for outcome in outcomes:
            run = access.ledger.claim()
            assert access.ledger.usage()["locked"]
            with pytest.raises(AppError, match="conflict"):
                access.ledger.claim()
            access.ledger.reserve(run, "ashby")
            if outcome == "interrupted":
                access.ledger.interrupt_board_search()
            else:
                access.ledger.finish(run, "ashby", outcome)
                with access.ledger.transaction() as state:
                    state.append("publish", {"run_id": run, "status": outcome, "cards": []})
                if outcome == "succeeded" or latest is None:
                    latest = run

        restored = Ledger(access.ledger.path, access.receipt, bytes, bytes,
                          authorization=access.ledger.authorization, source="ashby")
        usage = restored.usage()
        assert not usage["locked"]
        assert usage["used"] == len(outcomes)
        with restored.transaction() as state:
            assert (state.report["run_id"] if state.report else None) == latest
