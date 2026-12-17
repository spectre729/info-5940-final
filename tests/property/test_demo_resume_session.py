import pytest
from hypothesis import given, strategies as st

from app.contracts.types import AppError, Principal, PrincipalId
from app.profile.demo import ResumeSessions, ResumeState, resume_profile


@given(st.lists(st.sampled_from(("start", "preview", "use", "sample", "discard", "expire", "signout")), max_size=20))
def test_resume_session_state_matches_lifecycle(commands):
    now = 0
    sessions = ResumeSessions(Principal(PrincipalId("demo-user")), clock=lambda: now)
    profile = resume_profile("Built a TypeScript app.")
    active = None
    selected = False
    uploaded = None
    draft = None
    try:
        for command in commands:
            if command == "start":
                previous = active
                active = sessions.exchange(sessions.issue_bootstrap())
                selected, uploaded, draft = False, None, None
                if previous is not None:
                    with pytest.raises(AppError, match="unauthorized"):
                        sessions.snapshot(previous.session)
            elif active is not None:
                if command == "preview":
                    sessions.preview(active.session, profile)
                    draft = profile
                elif command == "use" and draft is not None:
                    sessions.select(active.session, use_resume=True, draft_version=draft.id)
                    selected, uploaded, draft = True, draft, None
                elif command == "sample":
                    sessions.select(active.session, use_resume=False)
                    selected = False
                elif command == "discard" and draft is not None:
                    sessions.discard(active.session, draft.id)
                    draft = None
                elif command in ("expire", "signout"):
                    if command == "expire":
                        now += 3599
                        pending = sessions.issue_bootstrap()
                        now += 1
                    else:
                        sessions.revoke(active.session, csrf=active.csrf)
                    with pytest.raises(AppError, match="unauthorized"):
                        sessions.snapshot(active.session)
                    assert sessions._resume == ResumeState()
                    active = sessions.exchange(pending) if command == "expire" else None
                    selected, uploaded, draft = False, None, None
            if active is not None:
                assert sessions.snapshot(active.session) == ResumeState(uploaded, draft, selected)
    finally:
        sessions.close()


@given(st.lists(st.sampled_from(("read", "update", "sign-in")), max_size=20))
def test_replay_updates_are_bound_to_the_observed_session_state(commands):
    sessions = ResumeSessions(Principal(PrincipalId("demo-user")))
    session = sessions.exchange(sessions.issue_bootstrap()).session
    active_state = None
    observed_session, observed_state = session, None
    try:
        for command in commands:
            if command == "read":
                observed_session, observed_state = session, sessions.replay(session)
            elif command == "sign-in":
                session = sessions.exchange(sessions.issue_bootstrap()).session
                active_state = None
            else:
                next_state = object()
                if observed_session != session:
                    with pytest.raises(AppError, match="unauthorized"):
                        sessions.update_replay(observed_session, observed_state, next_state)
                elif observed_state is not active_state:
                    with pytest.raises(AppError, match="conflict"):
                        sessions.update_replay(session, observed_state, next_state)
                else:
                    sessions.update_replay(session, observed_state, next_state)
                    active_state = next_state
            assert sessions.replay(session) is active_state
    finally:
        sessions.close()
