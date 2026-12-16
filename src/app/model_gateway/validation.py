"""C06. Resolve untrusted proposals against the actual, captured input only."""

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.contracts.types import (
    AppError, ClaimId, ConfirmedClaim, ErrorCode, ListingId, ProfileId, ProfileVersion, VersionId,
)


def require(condition: bool) -> None:
    if not condition:
        raise AppError(ErrorCode.VALIDATION)


class FitRule(StrEnum):
    DETAIL_INDEX = "detail_index_out_of_range"
    DUPLICATE_CITATION = "duplicate_match_or_gap"
    DUPLICATE_UNKNOWN = "duplicate_unknown"
    CLAIM_ID = "unknown_claim_id"
    SHARED_TERM_FORMAT = "invalid_shared_term"
    SHARED_TERM_EVIDENCE = "shared_term_missing_from_evidence"
    SKILL_LABEL = "shared_term_differs_from_skill_label"


class FitEvidenceError(AppError):
    def __init__(self, rule: FitRule, code: ErrorCode = ErrorCode.VALIDATION):
        super().__init__(code)
        self.rule = rule


def require_fit(condition: bool, rule: FitRule) -> None:
    if not condition:
        raise FitEvidenceError(rule)


def identifier(value: str) -> None:
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", value) is not None)


def bounded(value: str, limit: int) -> str:
    require(isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip()))
    require(not re.search(r"[\x00-\x08\x0b\x0e-\x1f\ud800-\udfff]", value))
    return value


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


def _unique_fields(pairs: list) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def parse[T: Output](schema: type[T], raw: bytes) -> T:
    require(isinstance(raw, bytes) and 0 < len(raw) <= 131_072)
    try:
        return schema.model_validate(json.loads(raw.decode("utf8"), object_pairs_hook=_unique_fields))
    except (ValueError, RecursionError):
        pass
    raise AppError(ErrorCode.VALIDATION)


Index = Annotated[int, Field(ge=0, lt=100)]
Ref = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,96}$")]


class Span(Output):
    source: Index
    excerpt: str = Field(min_length=1, max_length=2000)
    # Single-valued facts share a key across resumes. Descriptions use null.
    fact_key: str | None = Field(max_length=100)


class Extraction(Output):
    claims: list[Span] = Field(min_length=1, max_length=100)

    def resolve(self, sources: tuple[str, ...]) -> tuple[Span, ...]:
        seen = set()
        for span in self.claims:
            require(span.source < len(sources))
            require(bounded(span.excerpt, 2000) in sources[span.source])
            if span.fact_key is not None:
                bounded(span.fact_key, 100)
            key = span.source, span.excerpt
            require(key not in seen)
            seen.add(key)
        return tuple(self.claims)


class ToolIntent(Output):
    source: Literal["adzuna", "usajobs"]
    query: str = Field(min_length=1, max_length=120)


class Searches(Output):
    searches: list[ToolIntent] = Field(max_length=4)

    def resolve(self) -> tuple[ToolIntent, ...]:
        for intent in self.searches:
            require(bool(re.fullmatch(r"[\w .+#-]+", intent.query)) and
                    any(c.isalnum() for c in intent.query))
        return tuple(self.searches)


@dataclass(frozen=True, slots=True)
class Listing:
    """Ordered, verbatim details supplied by the listing adapter, never model text."""

    id: ListingId
    details: tuple[str, ...]

    def __post_init__(self):
        identifier(self.id)
        require(isinstance(self.details, tuple) and 1 <= len(self.details) <= 100)
        require(sum(len(bounded(text, 4000)) for text in self.details) <= 60_000)


@dataclass(frozen=True, slots=True)
class Arrangement:
    listing_id: ListingId
    profile_id: ProfileId
    version: VersionId
    claim_ids: tuple[ClaimId, ...]


def confirmed(profile: ProfileVersion) -> dict[str, ConfirmedClaim]:
    require(isinstance(profile, ProfileVersion) and 1 <= len(profile.claims) <= 100)
    identifier(profile.id)
    identifier(profile.profile_id)
    claims = {}
    for claim in profile.claims:
        require(isinstance(claim, ConfirmedClaim) and bool(claim.evidence))
        identifier(claim.id)
        bounded(claim.text, 2000)
        require(claim.id not in claims)
        claims[claim.id] = claim
    return claims


def eligible_bullets(profile: ProfileVersion) -> dict[str, ConfirmedClaim]:
    """Apply the same policy before disclosure to the model and on its response."""
    return {
        key: claim for key, claim in confirmed(profile).items()
        if claim.is_resume_bullet is True and claim.fact_key is None
        and any(e.excerpt == claim.text and e.source_ref.startswith(("text:", "pdf:"))
                for e in claim.evidence)
    }


class Order(Output):
    claim_ids: list[Ref] = Field(max_length=100)

    def resolve(self, profile: ProfileVersion, listing: Listing) -> Arrangement:
        claims = eligible_bullets(profile)
        require(len(set(self.claim_ids)) == len(self.claim_ids))
        require(all(key in claims for key in self.claim_ids))
        ids = tuple(claims[key].id for key in self.claim_ids)
        return Arrangement(listing.id, profile.profile_id, profile.id, ids)


class Match(Output):
    claim_id: Ref
    detail: Index
    shared_term: str = Field(min_length=1, max_length=80)


@dataclass(frozen=True, slots=True)
class Citation:
    claim: ConfirmedClaim
    detail: str
    shared_term: str


@dataclass(frozen=True, slots=True)
class Explanation:
    listing_id: ListingId
    profile_id: ProfileId
    version: VersionId
    matches: tuple[Citation, ...]
    # These listing requirements lack profile support. Never assert absence of a skill.
    unconfirmed_requirements: tuple[str, ...]
    unknowns: tuple[str, ...]
    # Only M03 can resolve eligibility from independently known constraints.
    eligibility: Literal["unknown"] = "unknown"

    def is_current(self, profile: ProfileVersion) -> bool:
        return (self.profile_id, self.version) == (profile.profile_id, profile.id)


class Fit(Output):
    matches: list[Match] = Field(max_length=20)
    gaps: list[Index] = Field(max_length=50)
    unknowns: list[Literal["work authorization", "clearance", "location", "work arrangement",
                           "experience", "posting date", "qualification"]] = Field(max_length=7)

    def resolve(self, profile: ProfileVersion, listing: Listing) -> Explanation | None:
        claims = confirmed(profile)
        indices = [m.detail for m in self.matches] + self.gaps
        require_fit(all(i < len(listing.details) for i in indices), FitRule.DETAIL_INDEX)
        pairs = {(m.claim_id, m.detail) for m in self.matches}
        require_fit(len(pairs) == len(self.matches) and len(set(self.gaps)) == len(self.gaps),
                    FitRule.DUPLICATE_CITATION)
        require_fit(len(set(self.unknowns)) == len(self.unknowns), FitRule.DUPLICATE_UNKNOWN)
        if not self.matches:
            return None
        citations = []
        for match in self.matches:
            require_fit(match.claim_id in claims, FitRule.CLAIM_ID)
            claim, detail = claims[match.claim_id], listing.details[match.detail]
            try:
                term = bounded(match.shared_term, 80)
            except AppError:
                raise FitEvidenceError(FitRule.SHARED_TERM_FORMAT) from None
            require_fit(term == term.strip() and any(c.isalnum() for c in term)
                        and term.casefold() not in {"a", "an", "and", "or", "the", "with", "for", "in", "to"},
                        FitRule.SHARED_TERM_FORMAT)
            # A language suffix is part of the token, even though it is punctuation.
            pattern = re.compile(r"(?<![\w+#])" + re.escape(term) + r"(?![\w+#])", re.IGNORECASE)
            require_fit(bool(pattern.search(claim.text) and pattern.search(detail)), FitRule.SHARED_TERM_EVIDENCE)
            citations.append(Citation(claim, detail, term))
        return Explanation(
            listing.id, profile.profile_id, profile.id, tuple(citations),
            tuple(listing.details[i] for i in self.gaps), tuple(self.unknowns),
        )
