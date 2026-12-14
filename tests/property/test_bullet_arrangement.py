from hypothesis import given, strategies as st
import pytest

from app.contracts.types import AppError, ConfirmedClaim, Evidence, ProfileVersion
from app.model_gateway.validation import Listing, Order


@given(st.lists(st.sampled_from(["sql", "python", "education", "unknown"]), max_size=8))
def test_only_unique_original_bullets_resolve_in_requested_order(ids):
    claims = tuple(
        ConfirmedClaim(key, key, (Evidence(key, "text:1:resume", key),), is_resume_bullet=original)
        for key, original in (("sql", True), ("python", True), ("education", False))
    )
    profile = ProfileVersion("student", "v1", claims)
    listing = Listing("reporting", ("Use SQL.",))
    order = Order(claim_ids=ids)
    if len(ids) == len(set(ids)) and set(ids) <= {"sql", "python"}:
        assert order.resolve(profile, listing).claim_ids == tuple(ids)
    else:
        with pytest.raises(AppError, match="validation"):
            order.resolve(profile, listing)
