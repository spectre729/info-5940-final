from base64 import b64encode
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.ashby_profile import JORDAN
from app.docker_demo import Access, approve, receive
from app.main import create_app
from app.openai_trial import local_overlay
from app.windows_review import Review
from test_ashby_demo import BOARD, row
from test_windows_review import ORIGIN, login


def test_demo_resume_lifecycle_and_private_match_evidence(tmp_path):
    journal = tmp_path / "receipts"
    access = Access(tmp_path / "usage", None, {}, "b" * 64,
                    lambda *message: receive(journal, message, public_board=True),
                    source="ashby", board=BOARD)
    approve(journal, access.binding, 1)
    access.ledger.provision()
    calls = []
    excerpt = "Built Tableau dashboards. Private resume marker."
    payload = {"kind": "text", "content": b64encode(excerpt.encode()).decode()}

    def dispatch(request):
        calls.append(request)
        assert str(request.url) == BOARD.endpoint and not request.content
        return httpx.Response(200, json={"apiVersion": "1", "jobs": [
            row("one", title="Reporting Engineer", descriptionPlain="Build dashboards with Tableau."),
        ]})

    def backend():
        return Review(access, lambda: httpx.MockTransport(dispatch), profile=JORDAN,
                      report_overlay=local_overlay, session_profiles=True)

    service = backend()
    app = create_app(service, origin=ORIGIN)
    with TestClient(app, base_url=ORIGIN) as client, TestClient(app, base_url=ORIGIN) as earlier:
        login(client, service)
        assert client.get("/api/profile").json()["demo_profiles"]["selected"] == "sample"
        invalid = {"kind": "pdf", "content": b64encode(b"invalid PDF").decode()}
        assert client.post("/api/review/profile/resume", json=invalid).status_code == 422
        assert client.post("/api/review/profile/resume", json=payload, headers={"X-CSRF-Token": ""}).status_code == 403
        assert client.post("/api/review/profile/resume", json=payload).status_code == 204
        account = client.get("/api/profile").json()
        assert account["demo_profiles"]["selected"] == "sample"
        draft = account["demo_profiles"]["draft"]
        assert draft["claims"][0]["text"] == excerpt
        selection = {"profile": "resume", "draft_version": draft["id"]}
        assert client.put("/api/review/profile/selection", json=selection).status_code == 204
        resumed = client.get("/api/profile")
        assert resumed.headers["cache-control"] == "no-store"
        assert resumed.json()["profile"]["id"] == draft["id"]
        sample = client.post("/api/review/sample", json={"keywords": "Business Intelligence Analyst"}).json()
        assert sample["shortlist"][0]["support"]["citations"][0][0] == draft["claims"][0]["id"]
        ticket = client.post("/api/review/confirm", json={}).json()
        assert client.post("/api/review/run", json=ticket).json() == {"status": "succeeded"}
        report = client.get("/api/shortlist").json()["report"]
        card, = report["cards"]
        assert card["support"]["status"] == "local_match"
        assert card["support"]["citations"][0][0] == draft["claims"][0]["id"]
        assert client.put(f"/api/listings/{card['listing_id']}/status",
                          json={"status": "saved", "expected_revision": 0, "operation_id": "save"}).is_success
        assert client.get("/api/tracked").json()[0]["profile_version"] == draft["id"]
        assert client.put("/api/review/profile/selection", json={"profile": "sample"}).status_code == 204
        assert client.get("/api/shortlist").json()["report"]["cards"][0]["support"]["status"] == "no_match"
        assert client.put("/api/review/profile/selection", json={"profile": "resume"}).status_code == 204
        assert client.get("/api/profile").json()["profile"]["id"] == draft["id"]
        assert client.post("/api/review/profile/resume", json=payload).status_code == 204
        assert client.put("/api/review/profile/selection", json=selection).status_code == 409
        earlier.cookies.update(client.cookies)
        earlier.headers.update(client.headers)
        login(client, service)
        assert earlier.get("/api/profile").status_code == 401
        assert earlier.put("/api/review/profile/selection", json=selection).status_code == 401
        assert client.get("/api/profile").json()["demo_profiles"] == {
            "selected": "sample", "has_resume": False, "draft": None,
        }
        assert client.get("/api/tracked").json()[0]["card"]["status"] == "saved"
        assert client.post("/api/review/profile/resume", json=payload).status_code == 204
        assert client.delete("/api/session").status_code == 204
        login(client, service)
        assert client.get("/api/profile").json()["demo_profiles"]["draft"] is None
        assert client.post("/api/review/profile/resume", json=payload).status_code == 204
        old_cookie = client.cookies["__Host-u01-session"]

    restarted = backend()
    with TestClient(create_app(restarted, origin=ORIGIN), base_url=ORIGIN) as client:
        assert client.get("/api/profile", headers={"Cookie": f"__Host-u01-session={old_cookie}"}).status_code == 401
        login(client, restarted)
        assert not client.get("/api/profile").json()["demo_profiles"]["has_resume"]
        assert client.get("/api/shortlist").json()["report"]["run_id"] == report["run_id"]
    assert len(calls) == 1
    assert excerpt.encode() not in access.ledger.path.read_bytes()


def test_demo_accepts_text_bearing_pdf():
    service = Review(profile=JORDAN, session_profiles=True)
    path = Path("aidlc-docs/construction/job-application-agent/code/output/pdf/ashby-demo-resume.pdf")
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        login(client, service)
        assert client.post("/api/review/profile/resume", json={
            "kind": "pdf", "content": b64encode(path.read_bytes()).decode(),
        }).status_code == 204
        assert any("TypeScript" in claim["text"]
                   for claim in client.get("/api/profile").json()["demo_profiles"]["draft"]["claims"])
