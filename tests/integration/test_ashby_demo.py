import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app.contracts.types import AppError
from app.discovery.ashby import AshbyBoard
from app.discovery.manual import SearchOptions
from app.docker_demo import Access, approve, receive
from app.main import create_app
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
        assert health["limits"] == {"ashby": 1, "gemini": 0, "total": 1}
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
    assert access.ledger.usage()["remaining"] == {"ashby": 0}


def test_invalid_board_slug_cannot_change_destination():
    with pytest.raises(AppError):
        AshbyBoard("../internal", "Other")
