"""Offline review integration. No real provider, grant, credential store or account."""
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.contracts.types import AppError, ErrorCode
from app.foundation.access import CredentialPurpose
from app.foundation.review_budget import Ledger
from app.foundation.windows import KEYS, Receiver
from app.main import create_app
from app.windows_review import Review

ORIGIN = "https://127.0.0.1:8771"


class Access:
    def __init__(self, root):
        receiver = Receiver(root / "receipts")
        receiver.provision()
        self.ledger = Ledger(root / "usage", receiver, bytes, bytes)
        self.ledger.provision()
        self.enabled = True

    def authorize(self):
        if not self.enabled:
            raise AppError(ErrorCode.UNAVAILABLE)

    def credentials(self):
        self.authorize()
        return {k: b"abcde321" if k == CredentialPurpose.ADZUNA_APP_ID else b"AQ.dummy-key" for k in KEYS}


class Stub:
    def __init__(self):
        self.calls = []
        self.mode = "success"

    async def __call__(self, request):
        host = request.url.host
        self.calls.append(host)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("simulated")
        if self.mode == "redirect":
            return httpx.Response(302, headers={"Location": "https://invalid.example"})
        if host == "api.adzuna.com":
            assert request.url.params["results_per_page"] == "3"
            if self.mode == "rate_limit":
                return httpx.Response(429)
            row = dict(title="Data analyst", description="Python for analytics. Contact Example at someone@example.test.", id="job-a",
                       redirect_url="https://jobs.example.test/adzuna")
            other = dict(row, id="job-b", title="Analyst", redirect_url="https://jobs.example.test/two")
            rows = [row, other, dict(row, id="job-c", description="AQ.dummy-key")]
            if self.mode == "rejected":
                rows = [dict(row, description="AQ.dummy-key"), {"id": 2}, dict(row, id=True)]
            if self.mode == "mixed_links":
                rows[0] = dict(row, redirect_url="http://jobs.example.test/land/ad/810000001?v=Z%2B88%3D&utm_medium=api&utm_source=abcde321&app_id=abcde321&ref=a&ref=b#details")
                rows[1] = dict(other, redirect_url="https://jobs.example.test/two?utm_source=AQ.dummy-key")
            if self.mode == "partial":
                rows = [row, {"id": "malformed"}, row]
            if self.mode == "no_skills":
                rows = [dict(row, description="No matching keywords or email@example.test")]
            if self.mode == "empty":
                rows = []
            return httpx.Response(200, json={"results": rows})
        assert host == "generativelanguage.googleapis.com"
        payload = json.loads(request.content)
        data = json.loads(payload["contents"][0]["parts"][0]["text"])
        assert data["details"] == ["Python", "analytics"]
        assert b"someone@" not in request.content and b"https://" not in request.content
        assert b"AQ.dummy-key" not in request.content
        if self.mode == "model_error":
            return httpx.Response(503)
        match = dict(claim_id="claim-0", detail=0, shared_term="Python")
        fit = dict(matches=[match], gaps=[], unknowns=["work authorization"])
        return httpx.Response(200, json={"candidates": [
            dict(content=dict(parts=[dict(text=json.dumps(fit))]), finishReason="STOP")]})


def login(client, backend):
    origin = {"Origin": ORIGIN}
    assert client.post("/api/session", json={"token": backend.sessions.issue_bootstrap()},
                       headers=origin).status_code == 204
    client.headers.update({**origin, "X-CSRF-Token": client.cookies["__Host-u01-csrf"]})


def test_locked_and_no_automatic_routes(tmp_path):
    stub = Stub()
    access = Access(tmp_path)
    access.enabled = False
    for target in (None, access):
        service = Review(target, lambda: httpx.MockTransport(stub))
        with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
            assert client.get("/api/health").status_code == 401
            login(client, service)
            assert client.get("/api/health").json()["review"]["locked"]
            assert client.post("/api/review/confirm").status_code == 503
            for path in ("scans", "profile/confirm", "profile/imports", "delivery",
                         "scans/a/listings/b/bullet-preview"):
                assert client.post("/api/" + path, json={}).status_code == 404
    assert not stub.calls and access.ledger.usage()["used"] == 0


@pytest.mark.parametrize("mode,count", [("success", 3), ("partial", 2), ("model_error", 3),
                                        ("timeout", 1), ("redirect", 1), ("rate_limit", 1),
                                        ("no_skills", 1), ("empty", 1)])
def test_review_once(tmp_path, mode, count, caplog):
    stub = Stub()
    stub.mode = mode
    access = Access(tmp_path)
    service = Review(access, lambda: httpx.MockTransport(stub))
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        assert client.post("/api/review/confirm", headers={"X-CSRF-Token": "bad"}).status_code == 403
        ticket = client.post("/api/review/confirm").json()
        assert client.post("/api/review/run", json={**ticket, "version": "wrong"}).status_code == 403
        assert not stub.calls
        response = client.post("/api/review/run", json=ticket)
        assert response.status_code == 200
        assert client.post("/api/review/run", json=ticket).status_code == 403
        assert client.post("/api/review/confirm").status_code == 503
        assert client.get("/api/health").json()["review"]["used"] == count
        assert service.report() is not None
        result = client.get("/api/shortlist").json()
        assert "AQ.dummy-key" not in json.dumps(result) + caplog.text
        if mode == "success":
            assert len(result["shortlist"]) == 2
            assert len(result["report"]["cards"]) == 2
            assert result["report"]["sources"][0]["rejected_count"] == 1
            item = result["shortlist"][0]
            assert item["support"]["unknowns"] == ["work authorization"]
            status = "/api/listings/" + item["listing_id"] + "/status"
            data = dict(expected_revision=0, operation_id="manual", status="applied")
            assert client.put(status, json=data).status_code == 200
            assert client.put(status, json=data).status_code == 409
        elif mode == "partial":
            assert len(result["shortlist"]) == 1
        elif mode == "model_error":
            assert not result["shortlist"] and len(result["report"]["cards"]) == 2
        elif mode in ("no_skills", "empty"):
            assert not result["shortlist"] and result["report"]["status"] == "succeeded"
        else:
            assert result["report"]["status"] == "failed"
    fresh = Review(access, lambda: httpx.MockTransport(stub))
    with TestClient(create_app(fresh, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, fresh)
        assert client.get("/api/health").json()["review"]["locked"]
        assert client.post("/api/review/confirm").status_code == 503
        if mode == "success":
            assert client.get("/api/tracked").json()[0]["card"]["status"] == "applied"
    assert stub.calls == ["api.adzuna.com"] + ["generativelanguage.googleapis.com"] * (count - 1)


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    from app.windows_review import preview_server

    with TemporaryDirectory() as folder:
        stub = Stub()
        access = Access(Path(folder))
        # Rehearse the second search on the disposable mock ledger only.
        ledger = access.ledger
        run = ledger.claim()
        ledger.reserve(run, "adzuna")
        ledger.finish(run, "adzuna", "succeeded")
        with ledger.transaction() as state:
            state.append("publish", dict(run_id=run, status="failed", cards=[], sources=[
                dict(source="adzuna", error="validation", rejected_count=3)]))
        ledger.extend_once()
        stub.mode = "mixed_links"
        preview_server(Review(access, lambda: httpx.MockTransport(stub)))



def test_funded_readiness_is_read_only(tmp_path, monkeypatch):
    from app.foundation.windows import WindowsAccess
    from app.foundation.review_budget import AUTHORIZATION
    from app.windows_review import offline_readiness

    (tmp_path / "providers.v1.dpapi").write_bytes(b"synthetic")
    access = WindowsAccess(tmp_path)
    limits = {"adzuna": 1, "usajobs": 0, "gemini": 2, "total": 3}
    record = dict(authorization=AUTHORIZATION, bundle=access.fingerprint, limits=limits,
                  manual_only=True, adzuna_free_only=True, adzuna_evaluation_rights=True,
                  gemini_billing_disabled=True, gemini_free_capacity=True)
    monkeypatch.setattr("app.foundation.windows.unseal", bytes)
    path = tmp_path / "review-adzuna.dpapi"
    path.write_bytes(json.dumps(record).encode())
    with pytest.raises(FileNotFoundError):
        access.authorize()
    info = offline_readiness(access)
    service = Review(readiness=info)
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        assert client.get("/api/health").status_code == 401
        login(client, service)
        status = client.get("/api/health").json()["review"]
        assert status["team_confirmed"] and status["locked"] and status["limits"] == limits
        assert status["remaining"] is None and "bundle" not in status
        assert client.post("/api/review/confirm").status_code == 503
        assert client.post("/api/review/run", json={"nonce": "fake", "version": "sample-v1"}).status_code == 403
    assert not access.ledger.path.exists()
    for field, value in (("limits", {**limits, "gemini": 3}), ("limits", {**limits, "usajobs": 1}), ("bundle", "different"),
                         ("gemini_billing_disabled", False), ("manual_only", False)):
        path.write_bytes(json.dumps({**record, field: value}).encode())
        with pytest.raises(AppError):
            offline_readiness(access)


def test_academic_binding_refuses_replay_or_modified_grants(tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app import academic_review as demo
    from app.foundation import windows
    from app.foundation.review_budget import AUTHORIZATION, LIMITS

    class LocalChannel:
        def __init__(self):
            self.pinned = None
            self.receipt = Receiver(tmp_path / "witness")
            self.receipt.provision()

        def send(self, action, digest):
            if action == "enroll" and self.pinned is None:
                self.pinned = digest
            elif action != "binding" or self.pinned != digest:
                raise AppError(ErrorCode.FORBIDDEN)

    for module in (demo, windows):
        monkeypatch.setattr(module, "dpapi", bytes)
        monkeypatch.setattr(module, "unseal", bytes)
    (tmp_path / "providers.v1.dpapi").write_bytes(b"dummy")
    cert = tmp_path / "localhost.crt"
    cert.write_bytes(b"test-only")
    channel = LocalChannel()
    access = demo.AcademicAccess(tmp_path, channel)
    funding = dict(authorization=AUTHORIZATION, bundle=access.fingerprint, limits=LIMITS,
                   manual_only=True, adzuna_free_only=True, adzuna_evaluation_rights=True,
                   gemini_billing_disabled=True, gemini_free_capacity=True)
    (tmp_path / "review-adzuna.dpapi").write_text(json.dumps(funding))
    access.provision_once()
    assert not access.ledger.usage()["locked"]
    run = access.ledger.claim()
    access.ledger.reserve(run, "adzuna")
    again = demo.AcademicAccess(tmp_path, channel)
    again.authorize()
    assert again.ledger.usage()["remaining"] == {"adzuna": 0, "gemini": 2}
    with pytest.raises(AppError):
        again.provision_once()
    with pytest.raises(AppError):
        again.ledger.claim()
    original = access.grant.read_bytes()
    for key, value in (
        ("expires", datetime.now(UTC).isoformat()),
        ("expires", (datetime.now(UTC) + timedelta(hours=1)).isoformat()),
        ("manual_only", False), ("model", "other"), ("port", 8774),
        ("limits", {**LIMITS, "total": 4}), ("certificate", "changed")
    ):
        access.grant.write_text(json.dumps({**json.loads(original), key: value}))
        with pytest.raises(AppError):
            again.authorize()
    access.grant.write_bytes(original)
    cert.write_bytes(b"replaced")
    with pytest.raises(AppError):
        again.authorize()
    assert access.ledger.usage()["used"] == 1


CASES = json.loads((Path(__file__).parents[1] / "fixtures/adzuna-review-cases.json").read_text())


def review_page(rows):
    from app.discovery.sources import _decode
    from app.windows_review import safe_record

    credentials = {CredentialPurpose.ADZUNA_APP_ID: b"abcde321",
                   CredentialPurpose.ADZUNA_APP_KEY: b"dummy-only-application-secret",
                   CredentialPurpose.MODEL_KEY: b"dummy-model-secret"}
    return _decode("adzuna", json.dumps({"results": rows}).encode(), datetime.now(UTC),
                   review_safe=lambda p: safe_record(p, credentials))


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["name"])
def test_adzuna_case(case, caplog):
    raw = json.dumps({**CASES["base"], **case["patch"]})
    row = json.loads(raw.replace("{APP_ID}", "abcde321").replace("{ENCODED_ID}", "%2561bcde321")
                     .replace("{APP_KEY}", "dummy-only-application-secret"))
    for field in case.get("omit", []):
        del row[field]
    page = review_page([row])
    counts = page.review
    assert counts.returned == 1 and counts.overflow == 0
    assert counts.usable + counts.malformed + counts.protected == 1
    assert counts.withheld == int(case["proposed"] == "local")
    for value in ("dummy-only-application-secret", "dummy-model-secret", "access_token="):
        assert value not in repr(page) + caplog.text
    if case["proposed"] == "reject":
        assert not page.postings and page.rejected_count == 1
        return
    posting, = page.postings
    assert not page.rejected_count
    assert posting.url == (row["redirect_url"] if case["proposed"] == "linked" else None)
    assert posting.text == row["description"] and posting.title == row["title"]
    if row.get("id") is not None:
        assert posting.source_id == str(row["id"])
        assert posting.listing_id == review_page([CASES["base"]]).postings[0].listing_id


def test_review_identity_and_limits():
    base = CASES["base"]
    for url in [None, "javascript:alert(1)", "data:text/html,example", "file:///example",
                "https://host.test:0", "https://user@host.test", "//jobs.example.test"]:
        assert review_page([dict(base, id=None, redirect_url=url)]).rejected_count == 1
        assert review_page([dict(base, redirect_url=url)]).postings[0].url is None
    for value in [-1, 1.0, False, " ", "9" * 201, []]:
        assert review_page([dict(base, id=value)]).rejected_count == 1
    assert review_page([dict(base, id="001")]).postings[0].source_id == "001"
    page = review_page([base, dict(base, company=1), dict(base, title="abcde321"), base])
    assert page.review.model_dump() == dict(returned=4, usable=1, malformed=1, protected=1,
                                            overflow=1, withheld=0)
    assert page.rejected_count == 3


@pytest.mark.parametrize("mode,attempts", [("mixed_links", 4), ("timeout", 2), ("rejected", 2),
                                            ("model_error", 4), ("empty", 2)])
def test_two_manual_runs(tmp_path, mode, attempts, caplog):
    import sqlite3
    from contextlib import closing

    access = Access(tmp_path)
    ledger = access.ledger
    stub = Stub()

    def submit(mode):
        service = Review(access, lambda: httpx.MockTransport(stub))
        stub.mode = mode
        with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
            login(client, service)
            before = list(stub.calls)
            ticket = client.post("/api/review/confirm").json()
            assert stub.calls == before
            assert client.post("/api/review/run", json=ticket).status_code == 200
            assert client.post("/api/review/run", json=ticket).status_code == 403
            assert client.post("/api/review/confirm").status_code == 503
            return client.get("/api/shortlist").json()["report"]

    first = submit("rejected")
    assert first["status"] == "failed" and first["validation"]["protected"] == 1
    assert first["validation"]["malformed"] == 2 and len(stub.calls) == 1
    with closing(sqlite3.connect(ledger.path)) as db:
        prefix = db.execute("SELECT * FROM events ORDER BY seq").fetchall()
    ledger.extend_once()
    access.ledger = Ledger(ledger.path, ledger.receipt, bytes, bytes)
    assert access.ledger.usage()["limits"] == dict(adzuna=2, usajobs=0, gemini=2, total=4)
    assert access.ledger.usage()["remaining"] == dict(adzuna=1, gemini=2)
    second = submit(mode)
    if mode == "mixed_links":
        assert second["validation"] == dict(returned=3, usable=2, withheld=1, protected=1,
                                             malformed=0, overflow=0)
        assert len(second["cards"]) == 2
        assert sum(c["posting"]["url"] is None for c in second["cards"]) == 1
        assert all(c["support"]["status"] == "supported" for c in second["cards"])
    assert stub.calls == ["api.adzuna.com"] * 2 + ["generativelanguage.googleapis.com"] * (attempts - 2)
    assert ledger.usage()["used"] == attempts and ledger.usage()["locked"]
    assert ledger.usage()["attempts"]["adzuna-2"] == ("failed" if mode == "timeout" else "succeeded")
    with pytest.raises(AppError):
        ledger.extend_once()
    with pytest.raises(AppError):
        ledger.claim()
    with closing(sqlite3.connect(ledger.path)) as db:
        events = db.execute("SELECT * FROM events ORDER BY seq").fetchall()
    assert events[:5] == prefix and len(prefix) == 5
    assert "AQ.dummy-key" not in repr(events) + caplog.text + json.dumps(second)


@pytest.mark.parametrize("scheme", ["http", "https", "HTTP", "HTTPS"])
def test_redirect_is_original_for_public_tracking(scheme):
    base = CASES["base"]
    url = scheme + "://Jobs.Example.test/path?app_id=abcde321&utm_source=%2561bcde321&v=X%2B1&x=1&x=2#Job"
    for suffix in ("", "a" * 2200):
        posting, = review_page([dict(base, redirect_url=url + suffix)]).postings
        assert posting.url == url + suffix


@pytest.mark.parametrize("value", ["dummy-only-application-secret", "%2564ummy-only-application-secret",
                                    "dummy-model-secret", "%64ummy-model-secret", "x&api_key=private"])
def test_secret_in_tracking_never_reaches_card(value):
    base = CASES["base"]
    url = "http://jobs.example.test/?app_id=abcde321&utm_source=" + value
    page = review_page([dict(base, redirect_url=url)])
    assert page.review.withheld == 1 and page.postings[0].url is None


def test_standard_adzuna_path_protects_secret_and_keeps_app_id():
    from app.discovery.sources import _decode
    base = CASES["base"]
    original = "http://jobs.example.test/?app_id=abcde321&utm_source=abcde321"
    rows = [dict(base, redirect_url=original), dict(base, redirect_url=original + "&v=%2564ummy-secret")]
    page = _decode("adzuna", json.dumps(dict(results=rows)).encode(), datetime.now(UTC),
                   adzuna_key="dummy-secret")
    assert [p.url for p in page.postings] == [original, None]


def test_search_inputs_bound_to_ticket_and_sample_never_spends(tmp_path):
    access = Access(tmp_path)
    calls = []
    stub = Stub()

    async def dispatch(request):
        if request.url.host == "api.adzuna.com":
            calls.append((request.url.params["what"], request.url.params["where"]))
        return await stub(request)

    review = Review(access, lambda: httpx.MockTransport(dispatch))
    with TestClient(create_app(review, origin=ORIGIN), base_url=ORIGIN) as client:
        search = {"keywords": "Analyst", "location": "Seattle"}
        assert client.post("/api/review/sample", json=search, headers={"Origin": ORIGIN}).status_code == 401
        login(client, review)
        baseline = access.ledger.usage()
        assert client.post("/api/review/sample", json=search,
                           headers={"X-CSRF-Token": "wrong"}).status_code == 403
        sample = client.post("/api/review/sample", json=search).json()
        card, = sample["shortlist"]
        assert card["posting"]["source"] == "fixture"
        path = "/api/listings/" + card["listing_id"] + "/status"
        change = dict(expected_revision=0, operation_id="manual", status="applied")
        assert client.put(path, json=change).status_code == 200
        assert client.put(path, json=change).status_code == 409
        assert client.get("/api/tracked").json()[0]["card"]["status"] == "applied"
        assert not stub.calls and baseline == access.ledger.usage()
        assert client.get("/api/shortlist").json()["report"] is None
        ticket = client.post("/api/review/confirm", json=search).json()
        assert not stub.calls
        assert client.post("/api/review/run", json={**ticket, "keywords": "changed"}).status_code == 422
        assert not stub.calls
        assert client.post("/api/review/run", json=ticket).status_code == 200
        assert calls == [("Analyst", "Seattle")]
        spent = access.ledger.usage()
        assert spent["locked"] and spent["used"] == 3
        assert client.post("/api/review/sample", json={}).status_code == 200
        assert client.get("/api/shortlist").json()["report"]["sources"][0]["source"] == "adzuna"
        assert access.ledger.usage() == spent and len(stub.calls) == 3
