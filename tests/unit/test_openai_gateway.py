import asyncio
import json
from dataclasses import replace

import httpx
import pytest

from app.contracts.types import AppError, ErrorCode
from app.model_gateway.client import ModelGateway
from app.model_gateway.demo_replay import LISTING, LIVE_PROFILE, RESUME_LINES, RESUME_TEXT
from app.model_gateway.openai import ENDPOINT, MODEL, Terra
from app.model_gateway.validation import Extraction, Fit, Order, Searches


def response(content):
    return {"status": "completed", "output": [
        {"type": "message", "role": "assistant", "content": content},
    ]}


def test_terra_uses_each_gateway_tasks_schema():
    claim = next(claim for claim in LIVE_PROFILE.claims if "Python" in claim.text)
    claim = replace(claim, evidence=(replace(claim.evidence[0], source_ref="text:1:fictional"),))
    profile = replace(LIVE_PROFILE, claims=(claim,))
    detail = next(index for index, text in enumerate(LISTING.details) if "Python" in text)
    examples = {
        Extraction: {"claims": [{"source": 0, "excerpt": RESUME_LINES[0], "fact_key": None}]},
        Searches: {"searches": [{"source": "usajobs", "query": "Data Analyst"}]},
        Fit: {"matches": [{"claim_id": claim.id, "detail": detail, "shared_term": "Python"}],
              "gaps": [], "unknowns": []},
        Order: {"claim_ids": [claim.id]},
    }
    budgets = {Extraction: 8192, Searches: 512, Fit: 2048, Order: 4096}
    calls = []

    def handler(request):
        payload = json.loads(request.content)
        output = payload["text"]["format"]
        schema = next(schema for schema in examples if schema.__name__.lower() == output["name"])
        calls.append(schema)
        assert str(request.url) == ENDPOINT
        assert request.headers["Authorization"] == "Bearer sk-test"
        assert payload["model"] == MODEL and payload["store"] is False
        assert "tools" not in payload and payload["max_output_tokens"] == budgets[schema]
        assert output["strict"] and output["schema"] == schema.model_json_schema()
        return httpx.Response(200, json=response([
            {"type": "output_text", "text": json.dumps(examples[schema])},
        ]))

    model = ModelGateway(Terra(lambda: b"sk-test", transport=httpx.MockTransport(handler)))

    async def exercise():
        spans = await model.extract((RESUME_TEXT,))
        assert spans[0].excerpt == RESUME_LINES[0]
        searches = await model.plan_tools(profile)
        assert searches[0].query == "Data Analyst"
        fit = await model.explain(profile, LISTING)
        assert fit.matches[0].claim.id == claim.id
        order = await model.arrange(profile, LISTING)
        assert order.claim_ids == (claim.id,)

    asyncio.run(exercise())
    assert calls == [Extraction, Searches, Fit, Order]


@pytest.mark.parametrize(("status", "content", "code", "stage"), [
    (429, [], ErrorCode.RATE_LIMITED, "provider_http"),
    (200, [{"type": "output_text", "text": '{"claims":"private-response"}'}],
     ErrorCode.VALIDATION, "output_schema"),
    (200, [{"type": "refusal", "refusal": "private-response"}],
     ErrorCode.UNAVAILABLE, "response_refusal"),
])
def test_terra_failures_are_redacted_and_not_retried(status, content, code, stage, caplog):
    attempts = 0

    def handler(_):
        nonlocal attempts
        attempts += 1
        return httpx.Response(status, json={**response(content), "diagnostic": "private-response"},
                              headers={"Retry-After": "0"})

    model = ModelGateway(Terra(lambda: b"sk-private-test", transport=httpx.MockTransport(handler)))
    with pytest.raises(AppError) as error:
        asyncio.run(model.extract((RESUME_TEXT,)))
    assert error.value.code == code and attempts == 1
    assert f"stage={stage}" in caplog.text
    assert "sk-private-test" not in caplog.text and "private-response" not in caplog.text
