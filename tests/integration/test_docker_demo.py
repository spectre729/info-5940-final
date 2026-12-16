import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.contracts.types import AppError
from app.docker_demo import Access, approve, live_config, receive
from app.foundation.review_budget import EMPTY, connect
from app.main import create_app
from app.windows_review import Review
from test_windows_review import Stub, login, ORIGIN


@pytest.fixture
def configured(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_GEMINI_MODEL", "gemini-example")
    secret_dir = tmp_path / "secrets"
    secret_dir.mkdir()
    for name, value in {"adzuna_app_id": "abcde321", "adzuna_api_key": "AQ.dummy-key",
                        "gemini_api_key": "AQ.dummy-key"}.items():
        (secret_dir / name).write_text(value + "\n")
    configuration = live_config(secret_dir)
    journal = tmp_path / "receipts.db"
    access = Access(tmp_path / "usage.db", *configuration, lambda *message: receive(journal, message))
    return access, journal, secret_dir


def test_missing_or_changed_credentials_cannot_use_allowance(configured):
    access, journal, directory = configured
    with pytest.raises(sqlite3.OperationalError):
        access.authorize()
    assert not journal.exists() and not access.ledger.path.exists()
    approve(journal, access.binding, 1)
    (directory / "gemini_api_key").write_text("AQ.changed-key")
    replacement = Access(access.ledger.path, *live_config(directory), access.call)
    with pytest.raises(AppError):
        replacement.authorize()
    with pytest.raises(FileExistsError):
        approve(journal, replacement.binding, 1)
    (directory / "gemini_api_key").unlink()
    with pytest.raises(FileNotFoundError):
        live_config(directory)


def test_allowance_expiry_and_windows_extension_denied(configured):
    access, journal, _ = configured
    approve(journal, access.binding, 1)
    with pytest.raises(AppError):
        receive(journal, ("receipt", access.binding, 0, EMPTY, ("extend", "1" * 64)))
    with closing(connect(journal)) as db, db:
        db.execute("UPDATE allowance SET expires=?", ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(),))
    with pytest.raises(AppError):
        access.authorize()
    with pytest.raises(AppError):
        receive(journal, ("receipt", access.binding, 0, EMPTY, ("provision", "1" * 64)))


def test_receipts_prevent_second_claim_and_stale_state(configured):
    access, journal, _ = configured
    approve(journal, access.binding, 1)
    access.ledger.provision()
    stale = access.ledger.path.read_bytes()

    def claim():
        try:
            return access.ledger.claim()
        except AppError:
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: claim(), range(4)))
    run, = [result for result in results if result is not None]
    access.ledger.reserve(run, "adzuna")
    assert access.ledger.usage()["attempts"] == {"adzuna": "uncertain"}
    access.ledger.path.write_bytes(stale)
    with pytest.raises(AppError):
        access.ledger.usage()


def test_docker_review_uses_approved_model_and_grounded_matches(configured):
    access, journal, _ = configured
    approve(journal, access.binding, 1)
    access.ledger.provision()
    stub = Stub()

    async def dispatch(request):
        if request.url.host == "generativelanguage.googleapis.com":
            assert request.url.path.endswith("/gemini-example:generateContent")
        return await stub(request)

    service = Review(access, lambda: httpx.MockTransport(dispatch), model=access.model)
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        ticket = client.post("/api/review/confirm").json()
        assert not stub.calls
        assert client.post("/api/review/run", json=ticket).status_code == 200
        cards = client.get("/api/shortlist").json()["report"]["cards"]
        assert "Python for analytics" in str(cards[0]["support"])
        assert client.post("/api/review/run", json=ticket).status_code == 403
    assert stub.calls.count("api.adzuna.com") == 1
    assert stub.calls.count("generativelanguage.googleapis.com") == 2


def test_review_logs_rejected_evidence_without_listing_text(configured, caplog):
    access, journal, _ = configured
    approve(journal, access.binding, 1)
    access.ledger.provision()
    stub = Stub()

    async def dispatch(request):
        if request.url.host == "api.adzuna.com":
            return await stub(request)
        fit = dict(matches=[dict(claim_id="claim-0", detail=2, shared_term="Python")],
                   gaps=[], unknowns=[])
        return httpx.Response(200, json={"candidates": [
            dict(finishReason="STOP", content=dict(parts=[dict(text=json.dumps(fit))]))]})

    service = Review(access, lambda: httpx.MockTransport(dispatch), model=access.model)
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        ticket = client.post("/api/review/confirm").json()
        assert client.post("/api/review/run", json=ticket).status_code == 200
    assert "slot=fit-1 stage=evidence_validation" in caplog.text
    assert "slot=fit-2 stage=evidence_validation" in caplog.text
    assert "someone@example.test" not in caplog.text


@pytest.mark.parametrize("source_status", [200, 429])
def test_usajobs_only_docker_review(configured, source_status):
    adzuna, old_journal, directory = configured
    (directory / "usajobs_api_key").write_text("federal-test-key")
    (directory / "usajobs_email").write_text("tester@example.test")
    model, credentials, binding = live_config(directory, source="usajobs")
    assert binding != adzuna.binding
    assert {key.value for key in credentials} == {"usajobs-key", "usajobs-user-agent", "model-key"}
    journal = old_journal.with_name("federal-receipts.db")
    access = Access(adzuna.ledger.path.with_name("usajobs-usage.db"), model, credentials, binding,
                    lambda *message: receive(journal, message), source="usajobs")
    approve(journal, binding, 1)
    access.ledger.provision()
    assert not old_journal.exists() and not adzuna.ledger.path.exists()

    stub = Stub()
    requests = []

    async def dispatch(request):
        requests.append(request.url.host)
        if request.url.host != "data.usajobs.gov":
            return await stub(request)
        assert request.headers["Authorization-Key"] == "federal-test-key"
        assert request.headers["User-Agent"] == "tester@example.test"
        assert request.url.params["ResultsPerPage"] == "3"
        if source_status != 200:
            return httpx.Response(source_status)
        rows = []
        for idx in range(4):
            rows.append(dict(MatchedObjectId=f"federal-{idx}", MatchedObjectDescriptor=dict(
                PositionTitle=f"Data Analyst {idx}", OrganizationName="Example Office",
                PositionURI=f"https://www.usajobs.gov/job/{1000 + idx}",
                QualificationSummary=f"Python for analytics. {'federal-test-key' if idx == 2 else ''}",
            )))
        return httpx.Response(200, json={"SearchResult": {"SearchResultItems": rows}})

    service = Review(access, lambda: httpx.MockTransport(dispatch), model=model)
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        review = client.get("/api/health").json()["review"]
        assert review["source"] == "usajobs"
        assert review["limits"] == {"adzuna": 0, "usajobs": 1, "gemini": 2, "total": 3}
        stale = access.ledger.path.read_bytes()
        ticket = client.post("/api/review/confirm").json()
        assert client.post("/api/review/run", json=ticket).status_code == 200
        assert client.post("/api/review/run", json=ticket).status_code == 403
        report = client.get("/api/shortlist").json()["report"]
        assert report["sources"][0]["source"] == "usajobs"
        assert "federal-test-key" not in str(report)
        if source_status == 200:
            assert report["validation"]["protected"] == 1
            assert report["validation"]["overflow"] == 1
            assert len(report["cards"]) == 2
            assert "Python for analytics" in str(report["cards"][0]["support"])
        else:
            assert report["sources"][0]["error"] == "rate_limited"
    assert requests == ["data.usajobs.gov"] + ["generativelanguage.googleapis.com"] * (2 if source_status == 200 else 0)
    access.ledger.path.write_bytes(stale)
    with pytest.raises(AppError):
        access.ledger.usage()
