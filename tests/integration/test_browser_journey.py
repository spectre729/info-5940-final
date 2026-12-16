"""HTTP integration for the backend contract used by the B6 screens."""

import asyncio
import base64
import json
import time
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.delivery.service import DeliveryService
from app.delivery.smtp import MailOutcome
from app.discovery.sources import SourceClient
from app.foundation.storage import Store
from app.main import create_app
from app.model_gateway.client import ModelGateway
from app.web.routes import CSRF, SESSION, Backend

from test_foundation_restart import foundation, principal

ORIGIN = "https://127.0.0.1:8443"


class SyntheticProvider:
    async def generate(self, instruction, data):
        payload = json.loads(data)
        if "sources" in payload:
            answer = {"claims": [{"source": 0, "excerpt": "Built Python dashboards.", "fact_key": None}]}
        elif "searches" in instruction:
            answer = {"searches": [{"source": "adzuna", "query": "Python analyst"}]}
        elif "Choose a unique ordered subset" in instruction:
            answer = {"claim_ids": list(payload["claims"])}
        else:
            matching = next((i for i, text in enumerate(payload["details"]) if "Python" in text), None)
            answer = {"matches": [], "gaps": [], "unknowns": ["work authorization"]}
            if matching is not None:
                answer["matches"] = [{
                    "claim_id": next(iter(payload["claims"])), "detail": matching, "shared_term": "Python",
                }]
        return json.dumps(answer).encode()


def _login(client, backend):
    token = backend.sessions.issue_bootstrap()
    response = client.post("/api/session", json={"token": token}, headers={"Origin": ORIGIN})
    assert response.status_code == 204
    return token, {"Origin": ORIGIN, "X-CSRF-Token": client.cookies[CSRF]}


def _confirm(client, headers, *, operation="confirm"):
    encoded = base64.b64encode(b"- Built Python dashboards.").decode()
    draft = client.post(
        "/api/profile/imports", headers=headers,
        json={"sources": [{"kind": "text", "content": encoded}]},
    )
    assert draft.status_code == 201, draft.text
    item = draft.json()
    response = client.post("/api/profile/confirm", headers=headers, json={
        "draft_id": item["id"], "operation_id": operation, "expected_version": None,
        "edits": [{"claim_id": item["claims"][0]["id"], "action": "accept"}],
    })
    assert response.status_code == 200, response.text
    return response.json()


def _wait(client, path, *, delivery=False):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        response = client.get(path)
        assert response.status_code == 200, response.text
        view = response.json()
        if delivery and view["status"] not in ("not_attempted", "sending"):
            return view
        if not delivery and view["report"] is not None:
            return view
        time.sleep(0.01)
    pytest.fail("The synthetic scan did not finish")


@pytest.fixture
def backend(foundation, principal):
    store, _, _, _ = foundation
    mail = Mock()
    mail.send.return_value = MailOutcome.SENT
    fixture = (Path(__file__).parents[1] / "fixtures" / "listings.json").read_bytes()
    return Backend(
        store, ModelGateway(SyntheticProvider()), DeliveryService(store, mail), principal, fixture=fixture,
    ), mail


def test_local_origin_session_and_csrf_boundary(backend):
    service, _ = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        assert client.get("/api/profile").status_code == 401
        token, headers = _login(client, service)
        assert client.get("/api/session").status_code == 200
        cookies = {cookie.name: cookie for cookie in client.cookies.jar}
        assert cookies[SESSION].secure and cookies[SESSION].has_nonstandard_attr("HttpOnly")
        assert cookies[CSRF].secure
        assert client.post("/api/session", json={"token": token}, headers=headers).status_code == 401
        assert client.post("/api/scans", headers={"Origin": ORIGIN}).status_code == 403
        assert client.post("/api/scans", headers={**headers, "Origin": "https://elsewhere.test"}).status_code == 403
        assert client.get("/api/health", headers={"Host": "elsewhere.test"}).status_code == 403
        assert client.get("http://127.0.0.1:8443/api/health").status_code == 403
        assert "frame-ancestors 'none'" in client.get("/api/health").headers["Content-Security-Policy"]
        assert client.delete("/api/session", headers=headers).status_code == 204
        assert client.get("/api/profile").status_code == 401


def test_oversize_and_invalid_input_return_safe_errors(backend, monkeypatch):
    service, _ = backend
    monkeypatch.setattr("app.main.MAX_REQUEST_BYTES", 256)
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        response = client.post("/api/profile/imports", headers=headers, json={
            "sources": [{"kind": "paste", "content": "x" * 300}],
        })
        assert response.status_code == 413
        invalid = client.post("/api/profile/imports", headers=headers, json={"private": "sensitive-example"})
        assert invalid.status_code == 422
        assert "sensitive-example" not in invalid.text


def test_profile_pasted_scan_delivery_and_reviewed_bullet_journey(backend):
    service, mail = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        assert client.get("/api/profile").json() == {"profile": None}
        assert client.get("/api/shortlist").json()["report"] is None
        profile = _confirm(client, headers)
        assert profile["claims"][0]["is_resume_bullet"]
        assert client.get("/api/delivery").json()["settings"]["enabled"] is False
        settings = client.put("/api/delivery", headers=headers, json={
            "recipient": "student@example.test", "enabled": True, "expected_revision": 0, "operation_id": "opt-in",
        })
        assert settings.status_code == 200, settings.text
        response = client.post("/api/scans", headers=headers, json={
            "mode": "paste", "title": "Synthetic analyst", "text": "Python required.",
        })
        assert response.status_code == 202, response.text
        assert response.headers["Location"].startswith("/api/scans/")
        view = _wait(client, response.headers["Location"])
        item, = view["shortlist"]
        link = f"{response.headers['Location']}/listings/{item['listing_id']}"
        assert client.get(link).json()["details"] == ["Python required."]
        assert client.post(
            link + "/bullet-preview", headers=headers, json={"text": "browser-supplied"},
        ).status_code == 422
        preview_response = client.post(link + "/bullet-preview", headers=headers)
        assert preview_response.status_code == 201
        preview = preview_response.json()
        bullet, = preview["bullets"]
        assert bullet["text"] == "Built Python dashboards."
        assert client.post(
            f"/api/bullet-previews/{preview['id']}/decision", headers=headers, json={"accept": True},
        ).status_code == 204
        assert client.get(
            f"/api/listings/{item['listing_id']}/bullet-arrangement",
        ).json()["arrangement"]["claim_ids"] == [bullet["id"]]
        assert client.put(f"/api/listings/{item['listing_id']}/status", headers=headers, json={
            "status": "saved", "expected_revision": 0, "operation_id": "save-item",
        }).status_code == 200
        assert client.get("/api/shortlist").json()["shortlist"] == []
        assert _wait(client, response.headers["Location"] + "/delivery", delivery=True)["status"] == "sent"
        assert mail.send.call_count == 1

        replay = client.post("/api/scans", headers=headers, json={"mode": "fixture"})
        assert replay.status_code == 202, replay.text
        _wait(client, replay.headers["Location"])
        assert client.get(replay.headers["Location"] + "/delivery").json()["status"] == "not_attempted"
        assert mail.send.call_count == 1

        deletion = client.request("DELETE", "/api/profile", headers=headers, json={
            "expected_version": profile["id"], "operation_id": "delete-profile",
        })
        assert deletion.status_code == 204, deletion.text
        assert client.get("/api/profile").json() == {"profile": None}
        assert _confirm(client, headers, operation="new-profile")["profile_id"] != profile["profile_id"]


def test_live_scan_uses_stored_recipient_through_delivery_interface(backend):
    service, mail = backend
    release = Event()
    release.set()

    async def relay(_):
        assert await asyncio.to_thread(release.wait, 5)
        return httpx.Response(200, json={"results": [{
            "id": "synthetic-1", "title": "Analyst", "company": {"display_name": "Test lab"},
            "location": {"display_name": "NY"}, "description": "Python required.",
            "created": "2026-12-14T10:00:00Z", "redirect_url": "https://example.test/job",
        }]})

    service.sources = SourceClient(lambda _: b"synthetic-secret", transport=httpx.MockTransport(relay))
    service.enabled = frozenset(("adzuna",))
    service.scans = service._coordinator()
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        _confirm(client, headers)
        # The startup scan sees default-off consent. Wait for that attempt.
        deadline = time.monotonic() + 5
        while not (initial := client.get("/api/shortlist").json()["report"]):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        assert _wait(client, f"/api/scans/{initial['run_id']}/delivery", delivery=True)["status"] == "skipped"
        assert client.put("/api/delivery", headers=headers, json={
            "recipient": "student@example.test", "enabled": True, "expected_revision": 0, "operation_id": "opt-in",
        }).status_code == 200
        release.clear()
        try:
            response = client.post("/api/scans", headers=headers)
            assert response.status_code == 202, response.text
            joined = client.post("/api/scans", headers=headers)
            assert joined.status_code == 200 and joined.json()["joined"]
            assert joined.headers["Location"] == response.headers["Location"]
        finally:
            release.set()
        result = _wait(client, response.headers["Location"] + "/delivery", delivery=True)
        assert result["status"] == "sent"
        assert mail.send.call_args.args[0] == "student@example.test"
        assert mail.send.call_count == 1


def test_restart_restores_profile_and_delivery_prefs_but_requires_new_session(backend, foundation):
    service, mail = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as first:
        _, headers = _login(first, service)
        saved = _confirm(first, headers)
        old_session = first.cookies[SESSION]
        assert first.put("/api/delivery", headers=headers, json={
            "recipient": "student@example.test", "enabled": True, "expected_revision": 0, "operation_id": "opt-in",
        }).status_code == 200
    store, ledger, audit, _ = foundation
    reopened = Store(store.volume, audit, ledger)
    restarted = Backend(reopened, ModelGateway(SyntheticProvider()), DeliveryService(reopened, mail), service.principal)
    with TestClient(create_app(restarted, origin=ORIGIN), base_url=ORIGIN) as second:
        assert second.get("/api/profile", headers={"Cookie": f"{SESSION}={old_session}"}).status_code == 401
        _login(second, restarted)
        assert second.get("/api/profile").json()["profile"] == saved
        assert second.get("/api/delivery").json()["settings"] == {
            "revision": 1, "recipient": "student@example.test", "enabled": True,
        }
    mail.send.assert_not_called()


def test_browser_shell_and_local_assets_never_embed_private_state(backend):
    service, _ = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        public = client.get("/")
        assert public.status_code == 200
        assert 'data-postings="external"' in public.text
        assert "default-src 'self'" in public.headers["content-security-policy"]
        assert public.headers["cache-control"] == "no-store"
        for asset in ("app.js", "jobs.js", "job.js", "profile.js", "ui.js", "app.css", "plane.svg", "hills.svg"):
            assert client.get("/static/" + asset).status_code == 200
        assert client.get("/api/tracked").status_code == 401
        token, headers = _login(client, service)
        account = _confirm(client, headers)
        assert client.get("/").text == public.text
        assert all(secret not in public.text for secret in (token, account["id"], "Built Python dashboards."))
        assert client.get("/api/tracked").json() == []
        assert client.get("/api/health").json()["latest_scan_state"] is None


def test_synthetic_shell_restricts_postings_independently_of_model(backend):
    service, _ = backend
    app = create_app(service, origin=ORIGIN)
    app.state.synthetic_preview = True
    with TestClient(app, base_url=ORIGIN) as client:
        shell = client.get("/").text
        assert 'data-postings="local"' in shell and 'data-postings="external"' not in shell
        assert "Synthetic preview" in shell


def test_original_paste_link_survives_tracking_without_normalization(backend):
    service, _ = backend
    url = "https://careers.example.test/jobs/75/?utm_source=fixture&ref=A%2BB&ref=two#apply"
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        _confirm(client, headers)
        paste = {"mode": "paste", "text": "Python required.", "url": url}
        receipt = client.post("/api/scans", headers=headers, json=paste)
        card, = _wait(client, receipt.headers["Location"])["shortlist"]
        assert card["posting"]["url"] == url and card["status"] is None
        assert client.put(f"/api/listings/{card['listing_id']}/status", headers=headers, json={
            "status": "saved", "expected_revision": 0, "operation_id": "keep-url",
        }).status_code == 200
        replay = client.post("/api/scans", headers=headers, json={"mode": "fixture"})
        _wait(client, replay.headers["Location"])
        tracked, = client.get("/api/tracked").json()
        assert tracked["card"]["posting"]["url"] == url
        assert tracked["card"]["status"] == "saved" and tracked["card"]["revision"] == 1


@pytest.mark.parametrize("status", ["saved", "hidden", "applied", "rejected"])
def test_tracked_job_survives_later_scans_and_uses_latest_revision(backend, status):
    service, _ = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        account = _confirm(client, headers)

        def scan(text):
            response = client.post("/api/scans", headers=headers, json={"mode": "paste", "text": text})
            return _wait(client, response.headers["Location"])["report"]

        job = scan("Python required.")["cards"][0]
        url = f"/api/listings/{job['listing_id']}/status"
        decision = {"operation_id": "decide", "expected_revision": 0, "status": status}
        assert client.put(url, headers=headers, json=decision).status_code == 200
        repeat = scan("Python required.")
        scan("Another opportunity.")
        assert client.get("/api/health").json()["latest_scan_state"] == "succeeded"
        tracked, = client.get("/api/tracked").json()
        assert tracked["card"]["status"] == status and tracked["card"]["revision"] == 1
        assert tracked["run_id"] == repeat["run_id"] and tracked["current_profile"]
        assert client.put(url, headers=headers, json={**decision, "operation_id": "stale"}).status_code == 409
        draft = client.post("/api/profile/edits", headers=headers).json()
        edit = {"draft_id": draft["id"], "operation_id": "update", "expected_version": account["id"],
                "edits": [{"claim_id": draft["claims"][0]["id"], "action": "accept"}]}
        assert client.post("/api/profile/confirm", headers=headers, json=edit).status_code == 200
        assert client.get("/api/tracked").json()[0]["current_profile"] is False
        assert client.delete("/api/session", headers=headers).status_code == 204
        assert client.get("/api/tracked").status_code == 401


def test_discover_profile_sample_and_custom_live(backend, monkeypatch):
    service, mail = backend
    requests = []

    async def provider(request):
        requests.append(request.url.params)
        return httpx.Response(200, json={"results": [
            dict(id=456, title="Data engineer", description="Python required.",
                 redirect_url="http://jobs.example.test/456?utm_source=public&app_id=public")
        ]})

    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        sample = dict(mode="sample", search=dict(keywords="Python", location="New York"))
        assert client.post("/api/scans", headers=headers, json=sample).status_code >= 400
        profile = _confirm(client, headers)
        service.sources = SourceClient(lambda _: b"fake-only", transport=httpx.MockTransport(provider))
        service.enabled = frozenset(("adzuna",))
        service.scans = service._coordinator()
        with monkeypatch.context() as scoped:
            def unexpected(*args):
                pytest.fail("Sample Search dispatched a model call")
            scoped.setattr(ModelGateway, "explain", unexpected)
            scoped.setattr(ModelGateway, "plan_tools", unexpected)
            for location, expected in (("New York", 1), ("No matching city", 0)):
                sample["search"]["location"] = location
                response = client.post("/api/scans", headers=headers, json=sample)
                result = _wait(client, response.headers["Location"])
                assert len(result["shortlist"]) == expected
                assert all(card["posting"]["source"] == "fixture" for card in result["report"]["cards"])
                if expected:
                    citation = result["shortlist"][0]["support"]["citations"][0]
                    assert citation[0] == profile["claims"][0]["id"] and citation[-1] == "Python"
            assert not requests and not mail.send.called
        for invalid in ({"keywords": "http://invalid"}, {"keywords": "Data", "source": "other"},
                        {"keywords": "SQL", "location": "name@example.test"}):
            bad = client.post("/api/scans", headers=headers, json=dict(mode="live", search=invalid))
            assert 400 <= bad.status_code < 500
        assert not requests
        response = client.post("/api/scans", headers=headers, json={
            "mode": "live", "search": {"keywords": "Data engineer", "location": "Ithaca, NY"}})
        result = _wait(client, response.headers["Location"])
        assert len(requests) == 1
        assert requests[0]["what"] == "Data engineer" and requests[0]["where"] == "Ithaca, NY"
        assert result["shortlist"][0]["posting"]["url"].startswith("http://jobs.example.test/")
        assert client.get("/api/profile").json()["profile"]["id"] == profile["id"]


def test_fixture_detail_read_does_not_apply(backend):
    service, mail = backend
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        _, headers = _login(client, service)
        _confirm(client, headers)
        response = client.post("/api/scans", headers=headers, json={"mode": "fixture"})
        location = response.headers["Location"]
        card = _wait(client, location)["report"]["cards"][0]
        assert card["status"] is None
        assert client.get(f"{location}/listings/{card['listing_id']}").status_code == 200
        refreshed = client.get("/api/shortlist").json()["report"]["cards"]
        same, = [item for item in refreshed if item["listing_id"] == card["listing_id"]]
        assert same["status"] is None and same["revision"] == 0
        assert client.get("/api/tracked").json() == []
        mail.send.assert_not_called()
