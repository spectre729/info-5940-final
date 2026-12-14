"""Stable values shared by U01 services and adapters."""

from dataclasses import dataclass
from enum import StrEnum
from typing import NewType

PrincipalId = NewType("PrincipalId", str)
ProfileId = NewType("ProfileId", str)
VersionId = NewType("VersionId", str)
ClaimId = NewType("ClaimId", str)
EvidenceId = NewType("EvidenceId", str)
ListingId = NewType("ListingId", str)
ScanId = NewType("ScanId", str)
OperationId = NewType("OperationId", str)


class ErrorCode(StrEnum):
    VALIDATION = "validation"
    UNAUTHORIZED = "unauthorized"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    UNAVAILABLE = "unavailable"
    PARTIAL = "partial"


class AppError(Exception):
    """Safe error for a service or web boundary. Put private details in neither field."""

    def __init__(self, code: ErrorCode, operation_id: OperationId | None = None):
        self.code = code
        self.operation_id = operation_id
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class Principal:
    """Server-authenticated identity supplied by the local session boundary."""

    id: PrincipalId


@dataclass(frozen=True, slots=True)
class Evidence:
    id: EvidenceId
    source_ref: str
    excerpt: str


@dataclass(frozen=True, slots=True)
class ConfirmedClaim:
    id: ClaimId
    text: str
    evidence: tuple[Evidence, ...]
    fact_key: str | None = None
    is_resume_bullet: bool = False


@dataclass(frozen=True, slots=True)
class ProfileVersion:
    profile_id: ProfileId
    id: VersionId
    claims: tuple[ConfirmedClaim, ...]
    preferences: tuple[tuple[str, str], ...] = ()


class UserStatus(StrEnum):
    SAVED = "saved"
    HIDDEN = "hidden"
    APPLIED = "applied"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class ListingDecision:
    listing_id: ListingId
    status: UserStatus
    revision: int
    profile_id: ProfileId
