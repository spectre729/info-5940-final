"""GPT-6.1 Terra transport shared by the full app and restricted fit trials."""

import json
import re
from collections.abc import Callable

import httpx

from app.contracts.types import ErrorCode
from app.model_gateway.client import TIMEOUT, ProviderFailure
from app.model_gateway.validation import Extraction, Fit, Order, Output, Searches

MODEL = "gpt-6.1-terra"
ENDPOINT = "https://api.openai.com/v1/responses"


class Terra:
    def __init__(self, credential: Callable[[], bytes], *,
                 transport: httpx.AsyncBaseTransport | None = None,
                 fit_output_tokens: int = 2048):
        self._credential = credential
        self._transport = transport
        self._limits = {Extraction: 8192, Searches: 512, Fit: fit_output_tokens, Order: 4096}

    async def generate_structured(self, schema: type[Output], instruction: str, data: str) -> bytes:
        key = self._credential()
        if not isinstance(key, bytes) or not re.fullmatch(rb"sk-[A-Za-z0-9_-]{1,509}", key):
            raise ProviderFailure(ErrorCode.UNAVAILABLE, "credential_format")
        payload = {
            "model": MODEL,
            "store": False,
            "instructions": instruction,
            "input": data,
            "reasoning": {"effort": "none"},
            "max_output_tokens": self._limits[schema],
            "text": {"format": {"type": "json_schema", "name": schema.__name__.lower(), "strict": True,
                                "schema": schema.model_json_schema()}},
        }
        headers = {"Authorization": f"Bearer {key.decode('ascii')}", "Accept-Encoding": "identity"}
        async with httpx.AsyncClient(transport=self._transport, trust_env=False, timeout=TIMEOUT,
                                     follow_redirects=False, headers=headers) as client:
            async with client.stream("POST", ENDPOINT, json=payload) as response:
                status = response.status_code
                if status != 200:
                    code = {429: ErrorCode.RATE_LIMITED, 408: ErrorCode.TIMEOUT,
                            504: ErrorCode.TIMEOUT}.get(status, ErrorCode.UNAVAILABLE)
                    raise ProviderFailure(code, "provider_http", status=status)
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > 262_144:
                        raise ProviderFailure(ErrorCode.VALIDATION, "response_size", status=200)
                    body.extend(chunk)
        try:
            envelope = json.loads(body)
            if envelope["status"] != "completed":
                raise ProviderFailure(ErrorCode.UNAVAILABLE, "response_incomplete", status=200)
            content = [part for item in envelope["output"]
                       if item["type"] == "message" and item["role"] == "assistant"
                       for part in item["content"]]
            if any(part["type"] == "refusal" for part in content):
                raise ProviderFailure(ErrorCode.UNAVAILABLE, "response_refusal", status=200)
            text, = [part["text"] for part in content if part["type"] == "output_text"]
            if isinstance(text, str):
                return text.encode("utf-8")
        except (KeyError, TypeError, ValueError, RecursionError):
            pass
        raise ProviderFailure(ErrorCode.UNAVAILABLE, "response_envelope", status=200)
