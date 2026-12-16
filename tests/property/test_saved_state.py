"""Replay explicit decisions across independent listings and storage reopens."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import pytest
from hypothesis import given, seed, settings, strategies as st

from app.contracts.types import AppError, ConfirmedClaim, Evidence, Principal, ProfileVersion, UserStatus
from app.foundation.access import PrivateVolume
from app.foundation.recovery import DeletionLedger
from app.foundation.storage import Store


@seed(2726)
@settings(max_examples=30, deadline=None)
@given(st.lists(st.tuples(st.sampled_from(["intern", "graduate"]),
                          st.sampled_from(list(UserStatus))), min_size=1, max_size=8))
def test_explicit_decisions_survive_reopens(actions):
    with TemporaryDirectory() as directory:
        root = Path(directory)

        def volume(name):
            path = root / name
            path.mkdir(mode=0o700)
            return PrivateVolume.open(path, root / "checkout", lambda _: name)

        ledger = DeletionLedger(volume("backup"), volume("checkpoint"), initialize=True)
        store = Store(volume("primary"), Mock(), ledger, initialize=True)
        user = Principal("student")
        claim = ConfirmedClaim("python", "Python", (Evidence("span", "resume", "Python"),))
        profile = ProfileVersion("candidate", "v1", (claim,))
        store.confirm_profile(user, profile, expected_version=None, operation_id="create")
        expected = {}
        for i, (key, status) in enumerate(actions):
            revision = expected.get(key, (None, 0))[1]
            store.set_status(user, profile.profile_id, key, status, expected_revision=revision,
                             operation_id=f"decision-{i}")
            expected[key] = (status, revision + 1)
            store = Store(store.volume, store.audit, ledger)
            for listing in ("intern", "graduate"):
                if listing in expected:
                    decision = store.listing_decision(user, profile.profile_id, listing)
                    assert (decision.status, decision.revision) == expected[listing]
                else:
                    with pytest.raises(AppError, match="not_found"):
                        store.listing_decision(user, profile.profile_id, listing)
