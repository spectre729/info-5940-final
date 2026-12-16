"""Operator-run GPT-6.1 Terra comparison for a completed, verified board scan."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

import httpx

from app.ashby_profile import ASHBY_SKILLS, JORDAN
from app.contracts.types import AppError, ErrorCode
from app.docker_demo import APP_UID, SAFE_ERRORS, SECRETS, STATE, Access, receiver_call
from app.foundation.review_budget import FIT_SLOTS, Ledger, check, connect
from app.model_gateway.client import TIMEOUT, ProviderFailure
from app.model_gateway.validation import Fit, FitEvidenceError
from app.shortlist.explanations import Support, explain, validated_listing
from app.windows_review import SAMPLE, ReviewReport, SkillGateway, attempt, network, skill_evidence, skill_patterns

MODEL = "gpt-6.1-terra"
ENDPOINT = "https://api.openai.com/v1/responses"
OUTPUT_LIMIT = 512
JOBS = STATE / "usajobs-usage.sqlite3"
TRIAL = Path("/var/lib/openai/usage.sqlite3")
ASHBY_JOBS = STATE / "ashby-usage.sqlite3"
ASHBY_TRIAL = Path("/var/lib/openai/ashby-usage.sqlite3")
ASHBY_PATTERNS = skill_patterns(ASHBY_SKILLS)
logger = logging.getLogger(__name__)


class Terra:
    def __init__(self, key: bytes, transport: httpx.AsyncBaseTransport):
        self.key, self.transport = key, transport

    async def generate(self, instruction: str, data: str) -> bytes:
        payload = {
            "model": MODEL,
            "store": False,
            "instructions": instruction,
            "input": data,
            "reasoning": {"effort": "none"},
            "max_output_tokens": OUTPUT_LIMIT,
            "text": {"format": {"type": "json_schema", "name": "fit", "strict": True,
                                "schema": Fit.model_json_schema()}},
        }
        headers = {"Authorization": f"Bearer {self.key.decode('ascii')}", "Accept-Encoding": "identity"}
        async with httpx.AsyncClient(transport=self.transport, trust_env=False, timeout=TIMEOUT,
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


def read_ledger(path, source, call=receiver_call, *, namespace=None):
    with closing(connect(path, read_only=True)) as db:
        row = db.execute("SELECT item FROM events WHERE seq=1").fetchone()
    check(row is not None)
    authorization = json.loads(row[0])["data"]
    check(bool(re.fullmatch(r"docker-[a-f0-9]{64}", authorization)))
    binding = authorization.removeprefix("docker-")

    def receipt(seq, head, change):
        check(change is None)
        prefix = (namespace,) if namespace else ()
        call(*prefix, "receipt", binding, seq, head, None)

    return Ledger(path, receipt, bytes, bytes, authorization=authorization, source=source)


def saved_report(path=JOBS, call=receiver_call, *, source="usajobs"):
    ledger = read_ledger(path, source, call)
    with ledger.transaction(read_only=True) as state:
        check(state.report is not None and state.published_spent.get(source) == "succeeded")
        report = ReviewReport.model_validate_json(json.dumps(state.report))
    check(report.profile_id == SAMPLE.profile_id and report.profile_version == SAMPLE.id)
    check(all(outcome.source == source for outcome in report.sources))
    return report


def fingerprint(data):
    return hashlib.sha256(data.encode()).hexdigest()


def ashby_context(report):
    return {
        "source_fingerprint": fingerprint(report.model_dump_json()),
        "profile_fingerprint": fingerprint(json.dumps(asdict(JORDAN), sort_keys=True)),
    }


def trial_access(report, key, path=TRIAL, call=receiver_call, *, source="usajobs"):
    check(bool(re.fullmatch(rb"sk-[A-Za-z0-9_-]{1,509}", key)))
    scope = json.dumps(ashby_context(report), sort_keys=True).encode() if source == "ashby" else b""
    binding = hashlib.sha256(
        MODEL.encode() + b"\0" + hashlib.sha256(key).digest() + report.model_dump_json().encode() + scope
    ).hexdigest()
    namespace = "ashby-openai" if source == "ashby" else "openai"
    return Access(path, MODEL, {}, binding, lambda *message: call(namespace, *message), source=None)


def ashby_candidates(report):
    ranked = []
    for card in report.cards:
        if (card.posting.source != "ashby" or card.posting.eligibility == "ineligible"
                or card.support.status != "unevaluated"):
            continue
        evidence = skill_evidence(validated_listing(card.listing_id, card.posting), ASHBY_PATTERNS)
        overlap = sum(any(ASHBY_PATTERNS[term].search(claim.text) for claim in JORDAN.claims)
                      for term in evidence)
        if overlap:
            title = card.posting.title.casefold()
            priority = 0 if title == "senior product engineer - americas" else (
                1 if "product engineer" in title and "americas" in title else 2)
            ranked.append((priority, -overlap, card.listing_id, card))
    return [card for _, _, _, card in sorted(ranked, key=lambda item: item[:3])]


async def compare(report, key, access, transport_factory=network, *, source="usajobs"):
    if source == "ashby":
        expected = ashby_candidates(report)
        profile = JORDAN
    else:
        expected = [card for card in report.cards
                    if card.posting.source == "usajobs" and card.posting.eligibility != "ineligible"
                    and card.support.status == "unavailable"
                    and skill_evidence(validated_listing(card.listing_id, card.posting))]
        profile = SAMPLE
    eligible = expected[:len(FIT_SLOTS)]
    check(bool(eligible))
    access.authorize()
    run = access.ledger.claim()

    async def connected():
        return True  # This CLI action is the operator's manual confirmation.

    results = []
    for slot, card in zip(FIT_SLOTS, eligible):
        rule = None

        async def fit(guard):
            provider = Terra(key, guard)
            gateway = SkillGateway(provider, profile=profile, patterns=ASHBY_PATTERNS) if source == "ashby" else SkillGateway(provider)
            return await explain(gateway, profile, card.listing_id, card.posting)

        try:
            support = await attempt(access, run, slot, connected, transport_factory, fit, model_url=ENDPOINT)
        except AppError as error:
            rule = error.rule.value if isinstance(error, FitEvidenceError) else None
            logger.warning("OpenAI trial fit unavailable run_id=%s slot=%s operation_id=%s error_code=%s evidence_rule=%s",
                           run, slot, error.operation_id, error.code.value, rule)
            support = Support(status="unavailable")
        result = {"listing_id": card.listing_id, "title": card.posting.title,
                  "openai_support": support.model_dump(mode="json")}
        if source == "usajobs":
            result["gemini_status"] = card.support.status
        elif support.status == "unavailable" and rule is not None:
            result["evidence_rule"] = rule
        results.append(result)

    comparison = {"run_id": run, "source_run_id": report.run_id, "model": MODEL, "results": results}
    if source == "ashby":
        comparison.update(ashby_context(report))
    with access.ledger.transaction() as state:
        state.append("publish", comparison)
    return comparison


def local_skill_evidence(card, support):
    """Find exact shared terms without treating them as a model recommendation."""
    if support.status not in ("unavailable", "unevaluated") or card.posting.eligibility == "ineligible":
        return support
    try:
        listing = validated_listing(card.listing_id, card.posting)
    except AppError:
        return support
    citations = []
    for term, detail in skill_evidence(listing, ASHBY_PATTERNS).items():
        pattern = ASHBY_PATTERNS[term]
        claim = next((claim for claim in JORDAN.claims if pattern.search(claim.text)), None)
        if claim is None:
            continue
        sentences = re.split(r"(?<=[.!?])\s+|\n+", detail)
        excerpt = next((text.strip() for text in sentences if pattern.search(text)), detail)
        citations.append((claim.id, tuple(item.id for item in claim.evidence), excerpt, term))
    return Support(status="local_match", citations=tuple(citations)) if citations else Support(status="no_match")


def local_overlay(report, supports=None):
    supports = supports or {}
    cards = tuple(card.model_copy(update={
        "support": local_skill_evidence(card, supports.get(card.listing_id, card.support)),
    }) for card in report.cards)
    return report.model_copy(update={"profile_id": JORDAN.profile_id, "profile_version": JORDAN.id, "cards": cards})


def ashby_overlay(report, path=ASHBY_TRIAL, call=receiver_call):
    """Combine local evidence with verified Terra results for the current snapshot."""
    supports = {}
    try:
        ledger = read_ledger(path, None, call, namespace="ashby-openai")
        with ledger.transaction(read_only=True) as state:
            result = state.report
            check(state.complete and result["model"] == MODEL and result["source_run_id"] == report.run_id)
            check(all(result.get(k) == v for k, v in ashby_context(report).items()))
            supports = {row["listing_id"]: Support.model_validate(row["openai_support"])
                        for row in result["results"]}
            check(0 < len(supports) == len(result["results"]) <= len(FIT_SLOTS))
            check(supports.keys() <= {card.listing_id for card in report.cards})
    except (*SAFE_ERRORS, KeyError):
        supports = {}
    return local_overlay(report, supports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("binding", "provision", "run", "result"))
    parser.add_argument("--source", choices=("usajobs", "ashby"), default="usajobs")
    args = parser.parse_args()
    action, source = args.action, args.source
    try:
        os.umask(0o077)
        check(os.geteuid() == APP_UID)
        if action == "result" and source == "ashby":
            ledger = read_ledger(ASHBY_TRIAL, None, namespace="ashby-openai")
            with ledger.transaction(read_only=True) as state:
                check(state.complete and state.report is not None)
                print(json.dumps(state.report, ensure_ascii=True))
            return
        with (SECRETS / "openai_api_key").open("rb") as secret:
            key = secret.read(514).rstrip(b"\r\n")
        report = saved_report(ASHBY_JOBS if source == "ashby" else JOBS, source=source)
        access = trial_access(report, key, ASHBY_TRIAL if source == "ashby" else TRIAL, source=source)
        if action == "binding":
            print(access.binding)
        elif action == "provision":
            access.authorize()
            access.ledger.provision()
            print("OpenAI comparison ledger provisioned.")
        elif action == "run":
            logging.getLogger("httpx").disabled = True
            logging.getLogger("httpcore").disabled = True
            print(json.dumps(asyncio.run(compare(report, key, access, source=source)), ensure_ascii=True))
        else:
            with access.ledger.transaction(read_only=True) as state:
                check(state.complete and state.report["source_run_id"] == report.run_id)
                print(json.dumps(state.report, ensure_ascii=True))
    except (*SAFE_ERRORS, KeyError):
        parser.exit(1, f"OpenAI comparison {action} unavailable. Check the archive and trial allowance.\n")


if __name__ == "__main__":
    main()
