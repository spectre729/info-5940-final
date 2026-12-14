from dataclasses import FrozenInstanceError

import pytest

from app.contracts.types import (
    AppError, ClaimId, ConfirmedClaim, ErrorCode, Evidence, EvidenceId,
    OperationId, ProfileId, ProfileVersion, VersionId,
)


def test_profile_versions_preserve_original_evidence():
    evidence = Evidence(EvidenceId("file-span"), "synthetic resume", "Built a dashboard.")
    claim = ConfirmedClaim(ClaimId("claim"), "Built a Python dashboard.", (evidence,))
    profile = ProfileVersion(ProfileId("profile"), VersionId("v1"), (claim,))

    assert profile.claims[0].evidence[0].excerpt == "Built a dashboard."
    with pytest.raises(FrozenInstanceError):
        profile.id = VersionId("v2")


def test_errors_offer_safe_code_and_correlation():
    error = AppError(ErrorCode.CONFLICT, OperationId("operation"))
    assert str(error) == "conflict"
    assert error.operation_id == "operation"
