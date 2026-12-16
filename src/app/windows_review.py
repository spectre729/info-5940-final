"""Opt-in, manual-only review. There is no scheduled work or live startup probe."""
import asyncio
import json
import logging
import re
import secrets
from dataclasses import replace
import sqlite3
import ssl
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import httpx
from fastapi import Request

from app.contracts.types import (
    AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId, Principal, PrincipalId,
    ProfileId, ProfileVersion, ScanId, VersionId,
)
from app.delivery.service import ScanStatus
from app.discovery.manual import SearchOptions, sample_jobs, sample_support
from app.discovery.scan import Card, ScanReport, SourceOutcome, _ordered
from app.discovery.sources import SEARCH_URLS, ReviewCounts, SourceClient, contains_secret
from app.foundation.access import CredentialPurpose, LocalSessions
from app.foundation.review_budget import FIT_SLOTS, check, one_search_limits
from app.foundation.windows import WindowsAccess, private_root, unseal
from app.main import create_app
from app.model_gateway.client import Gemini, ModelGateway
from app.model_gateway.validation import FitEvidenceError, FitRule, Listing, ToolIntent
from app.shortlist.decisions import Observation, merge_observations
from app.shortlist.explanations import Support, explain, validated_listing
from app.shortlist.ranking import classify_posting, posting_time, rank_key
from app.web.routes import Identifier, Input, StatusInput

MODEL = "gemini-3.8-flash"
MODEL_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
QUERY = "Data analyst"
SAMPLE = ProfileVersion(
    ProfileId("sample"), VersionId("sample-v1"),
    tuple(ConfirmedClaim(ClaimId(f"claim-{i}"), text,
                         (Evidence(EvidenceId(f"evidence-{i}"), "Synthetic resume", text),),
                         is_resume_bullet=True)
          for i, text in enumerate((
              "Built Python dashboards to track customer retention and product adoption.",
              "Wrote SQL queries to analyze purchasing patterns across 12,000 orders.",
              "Created Tableau reports for weekly operations reviews.",
          ))),
    (("Role", QUERY),),
)
BLOCKERS = [
    "Verify free-only Adzuna access and disabled Gemini billing.",
    "Verify permitted use of job text and the protected Windows configuration.",
]


class ReviewReport(ScanReport):
    # Earlier protected reports only have the combined rejected_count.
    validation: ReviewCounts | None = None


class Confirmation(Input):
    nonce: Identifier
    version: Identifier


class Guard(httpx.AsyncBaseTransport):
    """One attempt at the final transport boundary, including connection failures."""

    def __init__(self, access, run, slot, connected, transport, model_url, source_url=None):
        self.access, self.run, self.slot = access, run, slot
        self.connected, self.transport = connected, transport
        self.model_url = model_url
        self.source_url = source_url
        self.debited = False

    async def handle_async_request(self, request):
        source = self.slot == self.access.ledger.source
        check(source or self.slot in self.access.ledger.fit_slots)
        expected = (self.source_url or SEARCH_URLS[self.slot]) if source else self.model_url
        check(request.method == ("GET" if source else "POST"))
        check(str(request.url.copy_with(query=None)) == expected)
        if self.source_url is not None:
            check(source and not request.url.query)
        check(not self.debited and await self.connected())
        self.access.authorize()
        self.access.ledger.reserve(self.run, self.slot)
        self.debited = True
        return await self.transport.handle_async_request(request)


async def attempt(access, run, slot, connected, transport_factory, work, *, model_url=MODEL_URL, source_url=None):
    async with transport_factory() as transport:
        guard = Guard(access, run, slot, connected, transport, model_url, source_url)
        result = "failed"
        try:
            value = await work(guard)
            check(guard.debited)
            result = "succeeded"
            return value
        finally:
            if guard.debited:
                access.ledger.finish(run, slot, result)


def safe_record(posting, credentials):
    # The Adzuna ID is public attribution in a redirect. Always check the
    # actual keys independently, even if one happens to equal that ID.
    for field, value in posting.model_dump().items():
        if isinstance(value, str):
            secrets = tuple(raw.decode("ascii") for purpose, raw in credentials.items()
                            if field != "url" or purpose != CredentialPurpose.ADZUNA_APP_ID)
            if contains_secret(value, secrets):
                return False
    return True


# Only these fixed, non-personal labels can leave the Windows review as job evidence.
# Keep the complete original snippet and citation mapping on the user's machine.
_SKILLS = ("Python", "SQL", "Tableau", "Excel", "Power BI", "R programming", "statistics",
           "machine learning", "data analysis", "data visualization", "dashboards", "reporting",
           "analytics", "data engineering", "Snowflake", "Pandas", "Spark", "ETL", "SAS")
def skill_patterns(terms):
    return {term: re.compile(r"(?<![\w+#@])" + re.escape(term) + r"(?![\w+#@])", re.I)
            for term in terms}


_PATTERNS = skill_patterns(_SKILLS)


def skill_evidence(listing, patterns=_PATTERNS):
    return {term: detail for term, pattern in patterns.items()
            for detail in listing.details if pattern.search(detail)}


class SkillGateway(ModelGateway):
    def __init__(self, provider, *, profile=SAMPLE, patterns=_PATTERNS):
        super().__init__(provider)
        self.profile = profile
        self.patterns = patterns

    async def explain(self, profile, listing):
        check(profile == self.profile)
        evidence = skill_evidence(listing, self.patterns)
        check(evidence)
        # The model sees only the approved fictional claims and the fixed skill labels.
        result = await super().explain(profile, Listing(listing.id, tuple(evidence)))
        if result is None:
            return None
        matches = []
        for match in result.matches:
            original = evidence[match.detail]
            if match.shared_term.casefold() != match.detail.casefold():
                raise FitEvidenceError(FitRule.SKILL_LABEL, ErrorCode.UNAVAILABLE)
            matches.append(replace(match, detail=original))
        return replace(result, matches=tuple(matches))


async def discover(access, run, connected, transport_factory, options: SearchOptions, *, model=MODEL):
    if access.ledger.source == "ashby":
        return await discover_board(access, run, connected, transport_factory, options)
    credentials = access.credentials()
    source = access.ledger.source

    async def search():
        async def fetch(guard):
            adapter = SourceClient(credentials.__getitem__, transport=guard, retry=False, page_size=3,
                                   review_safe=lambda posting: safe_record(posting, credentials))
            return await adapter.search_page(ToolIntent(source=source, query=options.keywords),
                                             location=options.location)

        try:
            page = await attempt(access, run, source, connected, transport_factory, fetch)
            skipped = page.rejected_count
            return page.postings, page.review, SourceOutcome(source=source, rejected_count=skipped,
                error=ErrorCode.VALIDATION if skipped else None,
                last_success=None if skipped else datetime.now(UTC))
        except AppError as exc:
            return [], None, SourceOutcome(source=source, last_success=None, error=exc.code)

    rows, validation, outcome = await search()
    now = datetime.now(UTC)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE discovery_keys(profile_id, alias, listing_id)")
        observations = [Observation(p) for p in rows]
        merged, _ = merge_observations(db, SAMPLE.profile_id, observations)
    candidates = []
    for key, item in merged.items():
        job = item.posting
        if job.source != source or job.eligibility == "ineligible":
            continue
        try:
            terms = skill_evidence(validated_listing(key, job))
        except (AppError, ValueError):
            continue
        if terms:
            overlap = sum(any(_PATTERNS[t].search(c.text) for c in SAMPLE.claims) for t in terms)
            candidates.append((rank_key(job, overlap, key, now), key))

    selected = []
    seen = set()
    for _, key in sorted(candidates):
        fingerprint = merged[key].posting.fallback_id
        if fingerprint not in seen:
            selected.append(key)
            seen.add(fingerprint)
        if len(selected) == len(FIT_SLOTS):
            break

    async def fit(slot, key):
        async def evaluate(guard):
            provider = Gemini(model, lambda: credentials[CredentialPurpose.MODEL_KEY],
                              transport=guard, retry=False)
            return await explain(SkillGateway(provider), SAMPLE, key, merged[key].posting)
        try:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            return key, await attempt(access, run, slot, connected, transport_factory, evaluate,
                                      model_url=endpoint)
        except (AppError, ValueError) as error:
            operation = error.operation_id if isinstance(error, AppError) else None
            code = error.code if isinstance(error, AppError) else ErrorCode.VALIDATION
            stage = "model_request" if operation else (
                "evidence_validation" if code == ErrorCode.VALIDATION else "review_attempt")
            logging.getLogger(__name__).warning(
                "Review fit unavailable run_id=%s slot=%s stage=%s operation_id=%s error_code=%s",
                run, slot, stage, operation, code.value,
            )
            return key, Support(status="unavailable")

    fits = dict(await asyncio.gather(*(fit(slot, key) for slot, key in zip(FIT_SLOTS, selected))))
    cards = [Card(listing_id=k, posting=o.posting, stale=False,
                  freshness=classify_posting(posting_time(o.posting), now),
                  support=fits.get(k, Support(status="excluded" if o.posting.eligibility == "ineligible" else "unevaluated"))) for k, o in merged.items()]
    status = ScanStatus.SUCCEEDED
    if not cards and outcome.error:
        status = ScanStatus.FAILED
    elif outcome.error or any(f.status == "unavailable" for f in fits.values()):
        status = ScanStatus.PARTIAL
    return ReviewReport(validation=validation, run_id=ScanId(run), profile_id=SAMPLE.profile_id,
                        profile_version=SAMPLE.id, status=status, finished_at=datetime.now(UTC),
                        sources=(outcome,), cards=_ordered(cards, now))


async def discover_board(access, run, connected, transport_factory, options):
    board = access.board
    check(board is not None)

    async def fetch(guard):
        return await board.search_page(guard, options)

    try:
        page = await attempt(access, run, "ashby", connected, transport_factory, fetch,
                             source_url=board.endpoint)
    except AppError as error:
        return ReviewReport(run_id=ScanId(run), profile_id=SAMPLE.profile_id, profile_version=SAMPLE.id,
                            status=ScanStatus.FAILED, finished_at=datetime.now(UTC), cards=(),
                            sources=(SourceOutcome(source="ashby", last_success=None, error=error.code),))
    now = datetime.now(UTC)
    cards = [Card(listing_id=job.listing_id, posting=job, stale=False, support=Support(status="unevaluated"),
                  freshness=classify_posting(posting_time(job), now)) for job in page.postings]
    status = ScanStatus.PARTIAL if page.rejected_count else ScanStatus.SUCCEEDED
    return ReviewReport(run_id=ScanId(run), profile_id=SAMPLE.profile_id, profile_version=SAMPLE.id,
                        status=status, finished_at=now, cards=_ordered(cards, now),
                        sources=(SourceOutcome(source="ashby", last_success=now,
                                               rejected_count=page.rejected_count),))


def network():
    return httpx.AsyncHTTPTransport(trust_env=False, retries=0)


class Review:
    def __init__(self, access=None, transport_factory=network, *, readiness=None, model=MODEL,
                 blockers=BLOCKERS, source="adzuna", profile=SAMPLE, report_overlay=None):
        check(readiness is None or access is None)
        self.readiness = readiness
        self.sessions = LocalSessions(Principal(PrincipalId("local-student")))
        self.access = access
        self.transport_factory = transport_factory
        self.model = model
        self.blockers = blockers
        self.source = access.ledger.source if access else source
        self.profile = profile
        self.report_overlay = report_overlay
        self.pending = None
        self.running = False
        self.samples = {}

    def sample_report(self, options):
        now = datetime.now(UTC)
        if not self.samples:
            for job in sample_jobs(now):
                self.samples[job.listing_id] = Card(
                    listing_id=job.listing_id, posting=job, stale=False,
                    freshness=classify_posting(posting_time(job), now), support=sample_support(self.profile, job))
        rows = [card for card in self.samples.values() if options.matches(card.posting)]
        return ReviewReport(run_id=ScanId("sample"), profile_id=self.profile.profile_id,
                            profile_version=self.profile.id,
                            status=ScanStatus.SUCCEEDED, finished_at=now,
                            sources=(SourceOutcome(source="fixture", last_success=now),),
                            cards=_ordered(rows, now))

    def start(self):
        pass

    async def stop(self):
        self.pending = None

    def usage(self):
        info = dict(query=QUERY, blockers=self.blockers, source=self.source,
                    limits=one_search_limits(self.source), remaining=None, locked=True, running=self.running)
        if self.readiness is not None:
            info.update(self.readiness)
            info["locked"] = True
            return info
        if self.access:
            try:
                info.update(self.access.ledger.usage())
                self.access.authorize()
                info["blockers"] = []
            except Exception:
                info["locked"] = True
        return info

    def report(self):
        if not self.access:
            return None
        with self.access.ledger.transaction() as state:
            if not state.report:
                return None
            report = ReviewReport.model_validate_json(json.dumps(state.report))
            if self.report_overlay is not None:
                report = self.report_overlay(report)
            cards = []
            for card in report.cards:
                data = state.decisions.get(card.listing_id)
                if data:
                    card = Card.model_validate({**card.model_dump(), **data})
                cards.append(card)
            return report.model_copy(update={"cards": tuple(cards)})

    def review_routes(self, api, Owner):
        @api.get("/profile")
        def profile(_: Owner):
            return {"profile": self.profile}

        @api.get("/health")
        def health(_: Owner):
            return {"review": self.usage(), "sources": [], "model_mode": "manual"}

        @api.post("/review/sample")
        async def sample(_: Owner, options: SearchOptions):
            # Memory-only fictional records. Never claim, read credentials or dispatch.
            report = self.sample_report(options)
            return {"report": report, "shortlist": report.shortlist}

        @api.post("/review/confirm")
        async def confirm(_: Owner, request: Request, options: SearchOptions = SearchOptions(keywords=QUERY)):
            if not options.keywords and self.source != "ashby":
                raise AppError(ErrorCode.VALIDATION)
            check(not self.usage()["locked"])
            nonce = secrets.token_hex(24)
            self.pending = (nonce, request.cookies.get("__Host-u01-session"), time.monotonic() + 120, options)
            return {"nonce": nonce, "version": self.profile.id}

        @api.post("/review/run")
        async def run(_: Owner, request: Request, data: Confirmation):
            session = request.cookies.get("__Host-u01-session")
            if (not self.pending or data.version != self.profile.id or
                    self.pending[:2] != (data.nonce, session) or self.pending[2] <= time.monotonic()):
                raise AppError(ErrorCode.FORBIDDEN)
            options = self.pending[3]
            self.pending = None
            check(not self.usage()["locked"])
            run_id = self.access.ledger.claim()
            self.running = True
            lock = asyncio.Lock()

            async def connected():
                async with lock:
                    self.sessions.authenticate(session)
                    return not await request.is_disconnected()

            try:
                report = await discover(self.access, run_id, connected, self.transport_factory, options,
                                        model=self.model)
                with self.access.ledger.transaction() as state:
                    state.append("publish", report.model_dump(mode="json"))
                return {"status": report.status}
            finally:
                self.running = False

        @api.get("/shortlist")
        def shortlist(_: Owner):
            report = self.report()
            return {"report": report, "shortlist": report.shortlist if report else []}

        @api.get("/tracked")
        async def tracked(_: Owner):
            report = self.report()
            live = [(report.run_id, c) for c in report.cards] if report else []
            samples = [("sample", c) for c in self.samples.values()]
            return [dict(card=c, current_profile=True, run_id=run_id,
                         profile_version=self.profile.id) for run_id, c in live + samples if c.status]

        @api.get("/scans/{run_id}/listings/{listing_id}")
        def detail(_: Owner, run_id: Identifier, listing_id: Identifier):
            if run_id == "sample" and listing_id in self.samples:
                return validated_listing(listing_id, self.samples[listing_id].posting)
            report = self.report()
            if report and run_id == report.run_id:
                for card in report.cards:
                    if card.listing_id == listing_id:
                        return validated_listing(card.listing_id, card.posting)
            raise AppError(ErrorCode.NOT_FOUND)

        @api.put("/listings/{listing_id}/status")
        async def decide(_: Owner, listing_id: Identifier, data: StatusInput):
            if listing_id in self.samples:
                card = self.samples[listing_id]
                if card.revision != data.expected_revision:
                    raise AppError(ErrorCode.CONFLICT)
                result = dict(listing_id=listing_id, status=data.status, revision=card.revision + 1)
                self.samples[listing_id] = card.model_copy(update=result)
                return result
            if not self.access:
                raise AppError(ErrorCode.NOT_FOUND)
            with self.access.ledger.transaction() as state:
                if not state.report or not any(c["listing_id"] == listing_id for c in state.report["cards"]):
                    raise AppError(ErrorCode.NOT_FOUND)
                revision = state.decisions.get(listing_id, {}).get("revision", 0)
                if data.expected_revision != revision:
                    raise AppError(ErrorCode.CONFLICT)
                result = dict(listing_id=listing_id, status=data.status, revision=revision + 1)
                state.append("decision", result)
                return result


def serve(backend, cert, key, port, *, pinned=False, password=None, bootstrap=None):
    import uvicorn
    origin = f"https://127.0.0.1:{port}"
    app = create_app(backend, origin=origin)
    if hasattr(backend, "security_event"):
        @app.middleware("http")
        async def security_audit(request, call_next):
            response = await call_next(request)
            if response.status_code in (401, 403):
                backend.security_event("request_denied")
            elif request.url.path == "/api/session" and response.status_code == 204:
                backend.security_event("session_started" if request.method == "POST" else "session_ended")
            elif request.url.path == "/api/review/confirm" and response.status_code == 200:
                backend.security_event("review_confirmed")
            return response

    config = uvicorn.Config(app, host="127.0.0.1", port=port, workers=1, proxy_headers=False,
                            access_log=False, ssl_certfile=str(cert), ssl_keyfile=str(key),
                            ssl_keyfile_password=password)
    config.load()
    config.ssl.minimum_version = ssl.TLSVersion.TLSv1_2
    if not pinned:
        # Check OS trust and the actual listener's identity locally before use.
        context = ssl.create_default_context()
        from ssl import MemoryBIO
        cin, cout, sin, sout = (MemoryBIO() for _ in range(4))
        client = context.wrap_bio(cin, cout, server_hostname="127.0.0.1")
        server = config.ssl.wrap_bio(sin, sout, server_side=True)
        for _ in range(10):
            try:
                client.do_handshake()
                break
            except ssl.SSLWantReadError:
                sin.write(cout.read())
                try:
                    server.do_handshake()
                except ssl.SSLWantReadError:
                    pass
                cin.write(sout.read())
        else:
            raise RuntimeError("Local TLS verification failed")
    # The launcher consumes this once on a private pipe. Never send it to a log.
    if bootstrap is None:
        import sys
        check(not sys.stdout.isatty())
        print(backend.sessions.issue_bootstrap(), flush=True)
    else:
        # Bind exclusively before passing the token over the inherited pipe.
        import socket
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(("127.0.0.1", port))
            listener.listen()
            bootstrap(backend.sessions.issue_bootstrap())
            uvicorn.Server(config).run(sockets=[listener])
        return
    uvicorn.Server(config).run()


def preview_server(backend):
    import subprocess
    import tempfile
    import ssl

    with tempfile.TemporaryDirectory() as directory:
        cert, key = Path(directory) / "local.crt", Path(directory) / "local.key"
        config = Path(directory) / "cert.cnf"
        config.write_text("[req]\ndistinguished_name=dn\n[dn]\n", encoding="ascii")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-config", str(config), "-subj", "/CN=127.0.0.1", "-addext",
                        "subjectAltName=IP:127.0.0.1", "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True)
        print(ssl.PEM_cert_to_DER_cert(cert.read_text()).hex(), flush=True)
        serve(backend, cert, key, 8773, pinned=True)


def offline_readiness(access):
    funding = access.funding()
    blockers = []
    if not access.grant.is_file():
        blockers.extend([
            "Review the proposed Windows demo safeguards for HTTPS, storage and audit records.",
        ])
    if not access.ledger.path.is_file():
        blockers.append("Provision the protected usage ledger after the checks pass.")
    blockers.append("This window is read only. Live testing requires a verified launch.")
    return {"blockers": blockers, "limits": funding["limits"], "team_confirmed": True}


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--locked-preview", action="store_true")
    mode.add_argument("--readiness", action="store_true")
    mode.add_argument("--provision", action="store_true")
    args = parser.parse_args()
    logging.getLogger("httpx").disabled = True
    if args.locked_preview:
        check(not args.provision)
        # No live access object, credentials, private data or budget in this mode.
        preview_server(Review())
        return
    root = private_root()
    access = WindowsAccess(root)
    cert, key = root / "localhost.crt", root / "localhost.key"
    password = unseal((root / "localhost-pass.dpapi").read_bytes()).decode("ascii")
    if args.readiness:
        # No dispatch capability in the isolated diagnostic window. Only use the
        # local certificate pin there. The live worker still requires OS trust.
        import sys
        check(not sys.stdout.isatty())
        readiness = offline_readiness(access)
        print(ssl.PEM_cert_to_DER_cert(cert.read_text()).hex(), flush=True)
        serve(Review(readiness=readiness), cert, key, 8774, pinned=True, password=password)
        return
    access.authorize()
    if args.provision:
        access.ledger.provision()
        return
    access.ledger.usage()
    serve(Review(access), cert, key, 8775, password=password)


if __name__ == "__main__":
    main()
