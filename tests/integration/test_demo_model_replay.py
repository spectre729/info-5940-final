import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.contracts.types import AppError
from app.docker_demo import approve, receive
from app.main import create_app
from app.model_gateway.demo_replay import LISTING, LIVE_PROFILE
from app.openai_trial import ENDPOINT, replay_trial, run_replay_trial
from app.windows_review import Review
from test_windows_review import ORIGIN, login


def test_replay_validates_claims_fit_and_bullet_decisions():
    service = Review(session_profiles=True)
    path = "/api/review/model-replay"
    with TestClient(create_app(service, origin=ORIGIN), base_url=ORIGIN) as client:
        assert client.get(path).status_code == 401
        login(client, service)
        original_profile = client.get("/api/profile").json()

        def state():
            return client.get(path).json()["replay"]

        assert client.post(path + "/fit", json={}).status_code == 409
        assert client.post(path + "/extract", json={}).status_code == 204
        draft = state()["draft"]
        assert all(claim["evidence"] for claim in draft["claims"])
        decisions = [{"claim_id": claim["id"], "action": "accept"} for claim in draft["claims"]]
        decisions[2].update(action="correct", correction="Presented the project to my research team.")
        decisions[3]["action"] = "reject"
        confirm = {"draft_id": draft["id"], "edits": decisions}
        assert client.post(path + "/confirm", json=confirm).status_code == 204
        assert client.post(path + "/confirm", json=confirm).status_code == 409
        profile = state()["profile"]
        assert [claim["text"] for claim in profile["claims"]][2:] == [decisions[2]["correction"]]
        assert client.post(path + "/fit", json={}).status_code == 204
        fit = state()["fit"]
        assert fit["version"] == profile["id"]
        assert {item["shared_term"] for item in fit["matches"]} == {"SQL", "Python"}
        assert fit["unconfirmed_requirements"] == [LISTING.details[1]]
        assert fit["unknowns"] == ["work authorization"]
        assert client.post(path + "/fit", json={"invalid": True}).status_code == 204
        assert state()["fit"] is None and state()["fit_rule"] == "unknown_claim_id"
        assert client.get(path).json()["listing"]["details"] == list(LISTING.details)

        for accept in (True, False):
            assert client.post(path + "/arrange", json={}).status_code == 204
            proposal_id, order = state()["proposal"]
            assert order["claim_ids"] == [claim["id"] for claim in profile["claims"][:2]][::-1]
            assert client.post(path + "/bullets", json={"proposal_id": proposal_id, "accept": accept}).status_code == 204
            assert state()["accepted"] == order and state()["proposal"] is None
            assert state()["profile"] == profile
        account = client.get("/api/profile").json()
        assert account["profile"] == original_profile["profile"]
        assert account["demo_profiles"] == original_profile["demo_profiles"]
        assert client.post(path + "/live-fit", json={"confirmed": False}).status_code == 403
        assert client.post(path + "/live-fit", json={"confirmed": True}).status_code == 503
        login(client, service)
        assert state()["profile"] is None and state()["accepted"] is None


@pytest.mark.parametrize("valid", [True, False])
def test_live_replay_uses_one_receipted_request_with_only_fixed_inputs(tmp_path, valid):
    journal = tmp_path / "receiver"

    def call(namespace, *message):
        assert namespace == "replay-openai"
        receive(journal, message)

    access, key = replay_trial(LIVE_PROFILE, LISTING, tmp_path / "usage", call, key=b"sk-demo-test")
    approve(journal, access.binding, 1)
    access.ledger.provision()
    calls = []

    def dispatch(request):
        calls.append(request)
        assert str(request.url) == ENDPOINT
        payload = json.loads(request.content)
        sent = json.loads(payload["input"])
        assert sent == {"claims": {c.id: c.text for c in LIVE_PROFILE.claims}, "details": list(LISTING.details)}
        assert payload["store"] is False
        result = {"matches": [{"claim_id": "live-0" if valid else "invented", "detail": 0, "shared_term": "SQL"}],
                  "gaps": [1], "unknowns": ["work authorization"]}
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": json.dumps(result)}]},
        ]})

    async def connected():
        return True

    def execute():
        return asyncio.run(run_replay_trial(access, key, connected, lambda: httpx.MockTransport(dispatch)))

    explanation, status = execute()
    assert status == ("supported" if valid else "unavailable")
    assert bool(explanation) == valid
    assert access.ledger.usage()["limits"]["openai"] == 1
    with pytest.raises(AppError, match="conflict"):
        execute()
    assert len(calls) == 1
    with access.ledger.transaction() as ledger:
        assert ledger.report == {"run_id": ledger.run, "status": status, "model": access.model}
