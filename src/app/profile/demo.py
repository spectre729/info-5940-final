"""Session-only resume evidence for the Docker demo."""

from dataclasses import dataclass, replace
from textwrap import TextWrapper
from threading import RLock, Timer
from uuid import uuid4

from app.contracts.types import AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId
from app.contracts.types import ProfileId, ProfileVersion, VersionId
from app.foundation.access import LocalSessions
from app.profile.service import InvalidImport


def resume_profile(text: str) -> ProfileVersion:
    wrapper = TextWrapper(width=1000, break_long_words=False, break_on_hyphens=False)
    excerpts = []
    for line in text.splitlines():
        excerpts.extend(wrapper.wrap(line.strip()))
    excerpts = [item for item in dict.fromkeys(excerpts)
                if len(item) <= 2000 and any(letter.isalnum() for letter in item)][:100]
    if not excerpts:
        raise InvalidImport()
    claims = tuple(
        ConfirmedClaim(ClaimId(f"resume-claim-{index}"), text,
                       (Evidence(EvidenceId(f"resume-line-{index}"), "Uploaded resume", text),))
        for index, text in enumerate(excerpts)
    )
    return ProfileVersion(ProfileId(uuid4().hex), VersionId(uuid4().hex), claims)


@dataclass(frozen=True, slots=True)
class ResumeState:
    uploaded: ProfileVersion | None = None
    draft: ProfileVersion | None = None
    use_resume: bool = False

    def active(self, sample: ProfileVersion) -> ProfileVersion:
        return self.uploaded if self.use_resume and self.uploaded is not None else sample


class ResumeSessions(LocalSessions):
    """Keep resume data under the same lock and lifetime as the session credentials."""

    def __init__(self, principal, **kwargs):
        super().__init__(principal, **kwargs)
        self._lock = RLock()
        self._resume = ResumeState()
        self._replay = None
        self._expiry = None

    def exchange(self, bootstrap):
        with self._lock:
            tokens = super().exchange(bootstrap)
            self._clear_resume()
            session, _, deadline = self._session
            self._expiry = Timer(max(0, deadline - self._clock()), self._expire, (session,))
            self._expiry.daemon = True
            self._expiry.start()
            return tokens

    def authenticate(self, session, *, write=False, csrf=None):
        with self._lock:
            if self._session is not None and self._clock() >= self._session[2]:
                self._expire(self._session[0])
            return super().authenticate(session, write=write, csrf=csrf)

    def revoke(self, session, *, csrf):
        with self._lock:
            super().revoke(session, csrf=csrf)
            self._clear_resume()

    def _clear_resume(self):
        self._resume = ResumeState()
        self._replay = None
        if self._expiry is not None:
            self._expiry.cancel()
            self._expiry = None

    def _expire(self, session):
        with self._lock:
            if self._session is not None and self._session[0] == session:
                self._session = None
                self._clear_resume()

    def close(self):
        with self._lock:
            self._session = None
            self._bootstrap = None
            self._clear_resume()

    def snapshot(self, session):
        with self._lock:
            self.authenticate(session)
            return self._resume

    def remaining_ms(self, session):
        with self._lock:
            self.authenticate(session)
            return max(0, int((self._session[2] - self._clock()) * 1000))

    def replay(self, session):
        with self._lock:
            self.authenticate(session)
            return self._replay

    def update_replay(self, session, expected, updated):
        with self._lock:
            self.authenticate(session)
            if self._replay is not expected:
                raise AppError(ErrorCode.CONFLICT)
            self._replay = updated

    def preview(self, session, draft):
        with self._lock:
            self.authenticate(session)
            self._resume = replace(self._resume, draft=draft)

    def discard(self, session, version):
        with self._lock:
            self.authenticate(session)
            self._check_draft(version)
            self._resume = replace(self._resume, draft=None)

    def select(self, session, *, use_resume, draft_version=None):
        with self._lock:
            self.authenticate(session)
            if draft_version is not None:
                self._check_draft(draft_version)
                self._resume = ResumeState(uploaded=self._resume.draft, use_resume=True)
            elif use_resume and self._resume.uploaded is None:
                raise AppError(ErrorCode.NOT_FOUND)
            else:
                self._resume = replace(self._resume, use_resume=use_resume)

    def _check_draft(self, version):
        if self._resume.draft is None or self._resume.draft.id != version:
            raise AppError(ErrorCode.CONFLICT)
