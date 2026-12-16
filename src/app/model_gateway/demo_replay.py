"""Fictional inputs and validated model responses for the Docker walkthrough."""

import json
from dataclasses import dataclass, replace
from uuid import uuid4

from fastapi import Request
from pydantic import Field, StrictBool

from app.contracts.types import AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId
from app.contracts.types import ListingId, ProfileId, ProfileVersion, VersionId
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Arrangement, Explanation, FitEvidenceError, Listing, require
from app.profile.service import DraftId, ProfileDraft, Review, Source, extract_proposals, review_claims
from app.web.routes import SESSION, ClaimReview, Identifier, Input

RESUME_LINES = (
    "Automated weekly SQL reporting for the campus library.",
    "Built Python charts for a student research team.",
    "Presented the project at a campus showcase.",
    "Available for evening shifts.",
)
RESUME_TEXT = "\n".join("- " + line for line in RESUME_LINES)
LISTING_TITLE = "Junior Reporting Analyst"
LISTING = Listing(ListingId("model-replay-job"), (
    "Build SQL reports and publish Python charts for internal teams.",
    "One year of production Tableau experience is required.",
))
PROFILE_ID = ProfileId("model-replay-profile")
LIVE_PROFILE = ProfileVersion(
    PROFILE_ID, VersionId("model-replay-live-v1"),
    tuple(ConfirmedClaim(ClaimId(f"live-{index}"), line,
                         (Evidence(EvidenceId(f"live-evidence-{index}"), "Fictional resume", line),),
                         is_resume_bullet=True)
          for index, line in enumerate(RESUME_LINES[:2])),
)


class ReplayProvider:
    """Use canned output shapes with IDs from the fictional review snapshot."""

    def __init__(self, task, *, invalid=False):
        self.task = task
        self.invalid = invalid

    async def generate(self, instruction, data):
        payload = json.loads(data)
        if self.task == "extract":
            require(payload["sources"] == [RESUME_TEXT])
            response = {"claims": [{"source": 0, "excerpt": line, "fact_key": None}
                                   for line in RESUME_LINES]}
        elif self.task == "fit":
            if self.invalid:
                matches = [{"claim_id": "unknown-claim", "detail": 0, "shared_term": "SQL"}]
            else:
                matches = [{"claim_id": claim_id, "detail": 0, "shared_term": term}
                           for claim_id, text in payload["claims"].items()
                           for term in ("SQL", "Python") if term in text.split()]
            response = {"matches": matches[:20], "gaps": [1], "unknowns": ["work authorization"]}
        else:
            require(self.task == "arrange")
            response = {"claim_ids": list(reversed(payload["claims"]))}
        return json.dumps(response).encode()


@dataclass(frozen=True, slots=True)
class ReplayState:
    draft: ProfileDraft | None = None
    profile: ProfileVersion | None = None
    fit: Explanation | None = None
    fit_status: str | None = None
    fit_rule: str | None = None
    proposal: tuple[str, Arrangement] | None = None
    accepted: Arrangement | None = None
    live_fit: Explanation | None = None
    live_status: str | None = None


class ConfirmDraft(Input):
    draft_id: Identifier
    edits: tuple[ClaimReview, ...] = Field(min_length=1, max_length=len(RESUME_LINES))


class FitRequest(Input):
    invalid: StrictBool = False


class BulletDecision(Input):
    proposal_id: Identifier
    accept: StrictBool


class LiveConfirmation(Input):
    confirmed: StrictBool


class ModelReplay:
    def __init__(self, sessions, *, live_model=None, live_ready=None, live_fit=None):
        self.sessions = sessions
        self.live_model = live_model
        self.live_ready = live_ready
        self.live_fit = live_fit

    def register(self, api, Owner):
        @api.get("/review/model-replay")
        def read(_: Owner, request: Request):
            state = self.sessions.replay(request.cookies[SESSION])
            return {"replay": state or ReplayState(), "resume": RESUME_TEXT,
                    "listing": {"title": LISTING_TITLE, "details": LISTING.details},
                    "live_model": self.live_model, "live_ready": bool(self.live_ready and self.live_ready())}

        @api.post("/review/model-replay/extract", status_code=204)
        async def extract(_: Owner, request: Request):
            session = request.cookies[SESSION]
            current = self.sessions.replay(session)
            claims = await extract_proposals(ModelGateway(ReplayProvider("extract")),
                                             (Source("text", RESUME_TEXT.encode()),))
            draft = ProfileDraft(DraftId(uuid4().hex), PROFILE_ID, None, claims, ())
            self.sessions.update_replay(session, current, replace(current or ReplayState(), draft=draft))

        @api.post("/review/model-replay/confirm", status_code=204)
        def confirm(_: Owner, request: Request, data: ConfirmDraft):
            session = request.cookies[SESSION]
            current = self.sessions.replay(session)
            if current is None or current.draft is None or current.draft.id != data.draft_id:
                raise AppError(ErrorCode.CONFLICT)
            edits = tuple(Review(ClaimId(item.claim_id), item.action, item.correction) for item in data.edits)
            profile = ProfileVersion(PROFILE_ID, VersionId(uuid4().hex), review_claims(current.draft, edits))
            state = ReplayState(profile=profile, live_fit=current.live_fit, live_status=current.live_status)
            self.sessions.update_replay(session, current, state)

        @api.post("/review/model-replay/fit", status_code=204)
        async def fit(_: Owner, request: Request, data: FitRequest):
            session = request.cookies[SESSION]
            current = self._confirmed(session)
            rule = None
            try:
                explanation = await ModelGateway(ReplayProvider("fit", invalid=data.invalid)).explain(
                    current.profile, LISTING)
                status = "supported" if explanation else "no_match"
            except FitEvidenceError as error:
                explanation, status, rule = None, "unavailable", error.rule.value
            state = replace(current, fit=explanation, fit_status=status, fit_rule=rule)
            self.sessions.update_replay(session, current, state)

        @api.post("/review/model-replay/arrange", status_code=204)
        async def arrange(_: Owner, request: Request):
            session = request.cookies[SESSION]
            current = self._confirmed(session)
            order = await ModelGateway(ReplayProvider("arrange")).arrange(current.profile, LISTING)
            self.sessions.update_replay(session, current, replace(current, proposal=(uuid4().hex, order)))

        @api.post("/review/model-replay/bullets", status_code=204)
        def decide(_: Owner, request: Request, data: BulletDecision):
            session = request.cookies[SESSION]
            current = self._confirmed(session)
            if current.proposal is None or current.proposal[0] != data.proposal_id:
                raise AppError(ErrorCode.CONFLICT)
            order = current.proposal[1] if data.accept else current.accepted
            self.sessions.update_replay(session, current, replace(current, proposal=None, accepted=order))

        @api.post("/review/model-replay/live-fit", status_code=204)
        async def live_fit(_: Owner, request: Request, data: LiveConfirmation):
            if not data.confirmed:
                raise AppError(ErrorCode.FORBIDDEN)
            if self.live_fit is None:
                raise AppError(ErrorCode.UNAVAILABLE)
            session = request.cookies[SESSION]
            current = self.sessions.replay(session)

            async def connected():
                self.sessions.authenticate(session)
                return not await request.is_disconnected()

            explanation, status = await self.live_fit(connected)
            state = replace(current or ReplayState(), live_fit=explanation, live_status=status)
            self.sessions.update_replay(session, current, state)

    def _confirmed(self, session):
        state = self.sessions.replay(session)
        if state is None or state.profile is None:
            raise AppError(ErrorCode.CONFLICT)
        return state
