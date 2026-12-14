"""C03. Keep bounded drafts server-side. Only B1 can publish a confirmed version."""

import io
import logging
import time
from dataclasses import dataclass
from threading import RLock
from typing import Literal, NewType
from uuid import uuid4

from pypdf import PdfReader

from app.contracts.ports import ProfileStore
from app.contracts.types import (
    AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId, OperationId,
    Principal, ProfileId, ProfileVersion, VersionId,
)
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import bounded, identifier, require

DraftId = NewType("DraftId", str)
Preferences = tuple[tuple[str, str], ...]
logger = logging.getLogger(__name__)


class InvalidImport(AppError):
    message = "Use a smaller text-bearing PDF or UTF-8 file, or paste the profile text."

    def __init__(self):
        super().__init__(ErrorCode.VALIDATION)


@dataclass(frozen=True, slots=True)
class Source:
    kind: Literal["pdf", "text", "paste"]
    content: bytes | str

    def read(self) -> str:
        try:
            if self.kind == "paste":
                return bounded(self.content, 60_000)
            require(isinstance(self.content, bytes) and 0 < len(self.content) <= 5_242_880)
            if self.kind == "text":
                return bounded(self.content.decode("utf-8-sig"), 60_000)
            require(self.kind == "pdf" and self.content.startswith(b"%PDF-"))
            reader = PdfReader(io.BytesIO(self.content), strict=True)
            require(not reader.is_encrypted and 1 <= len(reader.pages) <= 40)
            pages = []
            remaining = 60_000
            for page in reader.pages:
                text = page.extract_text()
                remaining -= len(text)
                require(remaining >= 0)
                pages.append(text)
            return bounded("\n".join(pages), 60_000)
        except Exception:
            # Parser exceptions can contain file data. Never propagate them to the UI.
            pass
        raise InvalidImport()


@dataclass(frozen=True, slots=True)
class Proposal:
    id: ClaimId
    text: str
    evidence: tuple[Evidence, ...]
    fact_key: str | None
    is_resume_bullet: bool = False


def _bullet_excerpts(text: str) -> set[str]:
    """Index whole entries with and without markers, preserving interior source text."""
    entries: set[str] = set()
    lines: list[str] = []
    marker_indent = 0

    def finish() -> None:
        if lines:
            marked = "".join(lines).rstrip()
            entries.add(marked)
            entries.add(marked[1:].lstrip())
            lines.clear()

    for raw in text.splitlines(keepends=True):
        line = raw.lstrip()
        indent = len(raw[:len(raw) - len(line)].expandtabs())
        if len(line) >= 2 and line[0] in "-*•‣▪◦" and line[1].isspace():
            finish()
            if line[1:].strip():
                marker_indent = indent
                lines.append(line)
        elif lines and line and indent > marker_indent:
            lines.append(raw)
        else:
            finish()
    finish()
    return entries


@dataclass(frozen=True, slots=True)
class ProfileDraft:
    id: DraftId
    profile_id: ProfileId
    expected_version: VersionId | None
    claims: tuple[Proposal, ...]
    preferences: Preferences

    @property
    def conflicts(self) -> tuple[tuple[ClaimId, ...], ...]:
        groups: dict[str, list[Proposal]] = {}
        for claim in self.claims:
            if claim.fact_key:
                groups.setdefault(claim.fact_key, []).append(claim)
        return tuple(
            tuple(item.id for item in group) for group in groups.values()
            if len({item.text for item in group}) > 1
        )


@dataclass(frozen=True, slots=True)
class Review:
    claim_id: ClaimId
    action: Literal["accept", "correct", "reject", "defer"]
    correction: str | None = None


@dataclass(frozen=True, slots=True)
class _Pending:
    owner: Principal
    draft: ProfileDraft
    version: VersionId
    expires: float


def _preferences(pairs: Preferences) -> Preferences:
    require(isinstance(pairs, tuple) and len(pairs) <= 32)
    keys = set()
    for pair in pairs:
        require(isinstance(pair, tuple) and len(pair) == 2)
        key = bounded(pair[0], 64).strip().casefold()
        require(key not in keys)
        keys.add(key)
        bounded(pair[1], 500)
    return pairs


def _review(draft: ProfileDraft, edits: tuple[Review, ...]) -> tuple[ConfirmedClaim, ...]:
    require(isinstance(edits, tuple) and len(edits) == len(draft.claims))
    decisions = {}
    for edit in edits:
        require(isinstance(edit, Review))
        identifier(edit.claim_id)
        require(edit.claim_id not in decisions)
        require(edit.action in ("accept", "correct", "reject", "defer"))
        require(edit.action == "correct" or edit.correction is None)
        decisions[edit.claim_id] = edit

    accepted = []
    resolved = {}
    for proposal in draft.claims:
        require(proposal.id in decisions)
        edit = decisions[proposal.id]
        if edit.action in ("reject", "defer"):
            continue
        text = proposal.text if edit.action == "accept" else bounded(edit.correction, 2000)
        if proposal.fact_key:
            require(resolved.setdefault(proposal.fact_key, text) == text)
        accepted.append(ConfirmedClaim(
            proposal.id, text, proposal.evidence, fact_key=proposal.fact_key,
            is_resume_bullet=proposal.is_resume_bullet and text == proposal.text,
        ))
    for group in draft.conflicts:
        require(all(decisions[key].action != "defer" for key in group))
    require(bool(accepted))
    return tuple(accepted)


class ProfileService:
    """One instance per local app. Principal comes from the authenticated session."""

    def __init__(self, store: ProfileStore, gateway: ModelGateway):
        self._store = store
        self._gateway = gateway
        self._pending: dict[DraftId, _Pending] = {}
        self._lock = RLock()

    def _remember(self, principal: Principal, draft: ProfileDraft) -> ProfileDraft:
        with self._lock:
            now = time.monotonic()
            self._pending = {k: v for k, v in self._pending.items() if v.expires > now}
            if len(self._pending) >= 32:
                raise AppError(ErrorCode.UNAVAILABLE)
            self._pending[draft.id] = _Pending(principal, draft, VersionId(uuid4().hex), now + 3600)
        return draft

    async def propose_profile(
        self, principal: Principal, profile_id: ProfileId, sources: tuple[Source, ...],
        *, preferences: Preferences = (), expected_version: VersionId | None = None,
    ) -> ProfileDraft:
        """Review a complete import. Use edit_profile to revise a snapshot in place."""
        identifier(principal.id)
        identifier(profile_id)
        _preferences(preferences)
        try:
            existing = self.confirmed_profile(principal, profile_id)
        except AppError as error:
            if error.code != ErrorCode.NOT_FOUND or expected_version is not None:
                raise
        else:
            if existing.id != expected_version:
                raise AppError(ErrorCode.CONFLICT)
        if not isinstance(sources, tuple) or not 1 <= len(sources) <= 8:
            raise InvalidImport()
        if not all(isinstance(source, Source) for source in sources):
            raise InvalidImport()
        texts = tuple(source.read() for source in sources)
        bullets = tuple(
            _bullet_excerpts(text) if source.kind in ("pdf", "text") else set()
            for source, text in zip(sources, texts, strict=True)
        )
        refs = tuple(f"{s.kind}:{i}:{uuid4().hex}" for i, s in enumerate(sources, start=1))
        proposals = []
        for span in await self._gateway.extract(texts):
            evidence = Evidence(EvidenceId(uuid4().hex), refs[span.source], span.excerpt)
            key = None
            if span.fact_key is not None:
                # Unicode case folding can expand a key beyond B1's storage limit.
                key = bounded(" ".join(span.fact_key.casefold().split()), 100)
            original_bullet = key is None and span.excerpt in bullets[span.source]
            proposals.append(Proposal(ClaimId(uuid4().hex), span.excerpt, (evidence,), key,
                                      is_resume_bullet=original_bullet))
        draft = ProfileDraft(DraftId(uuid4().hex), profile_id, expected_version,
                             tuple(proposals), preferences)
        return self._remember(principal, draft)

    def edit_profile(self, principal: Principal, profile_id: ProfileId) -> ProfileDraft:
        current = self.confirmed_profile(principal, profile_id)
        claims = tuple(Proposal(c.id, c.text, c.evidence, c.fact_key, c.is_resume_bullet)
                       for c in current.claims)
        return self._remember(principal, ProfileDraft(
            DraftId(uuid4().hex), profile_id, current.id, claims, current.preferences,
        ))

    def _lookup(self, principal: Principal, draft_id: DraftId) -> _Pending:
        identifier(principal.id)
        identifier(draft_id)
        item = self._pending.get(draft_id)
        if item is None or item.expires <= time.monotonic():
            self._pending.pop(draft_id, None)
            raise AppError(ErrorCode.NOT_FOUND)
        if item.owner != principal:
            raise AppError(ErrorCode.FORBIDDEN)
        return item

    def abandon(self, principal: Principal, draft_id: DraftId) -> None:
        with self._lock:
            self._lookup(principal, draft_id)
            del self._pending[draft_id]

    def confirm_profile(
        self, principal: Principal, draft_id: DraftId, edits: tuple[Review, ...], *,
        expected_version: VersionId | None, operation_id: OperationId,
        preferences: Preferences | None = None,
    ) -> ProfileVersion:
        identifier(operation_id)
        with self._lock:
            item = self._lookup(principal, draft_id)
            draft = item.draft
            if draft.expected_version != expected_version:
                raise AppError(ErrorCode.CONFLICT, operation_id)
            snapshot = ProfileVersion(
                draft.profile_id, item.version, _review(draft, edits),
                draft.preferences if preferences is None else _preferences(preferences),
            )
            # Keep the same version and draft on a lost audit receipt for B1 replay.
            try:
                result = self._store.confirm_profile(
                    principal, snapshot, expected_version=expected_version, operation_id=operation_id,
                )
            except AppError as error:
                logger.warning("Profile confirmation failed", extra={
                    "operation_id": operation_id, "error_code": error.code.value,
                })
                raise
            del self._pending[draft_id]
            return result

    def confirmed_profile(self, principal: Principal, profile_id: ProfileId) -> ProfileVersion:
        identifier(principal.id)
        identifier(profile_id)
        return self._store.confirmed_profile(principal, profile_id)

    def delete_profile(self, principal: Principal, profile_id: ProfileId, *,
                       expected_version: VersionId, operation_id: OperationId) -> None:
        for value in (principal.id, profile_id, expected_version, operation_id):
            identifier(value)
        with self._lock:
            self._store.delete_profile(principal, profile_id, expected_version=expected_version,
                                       operation_id=operation_id)
            self._pending = {
                k: v for k, v in self._pending.items()
                if v.owner != principal or v.draft.profile_id != profile_id
            }
