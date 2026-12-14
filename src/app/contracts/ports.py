"""Persistence interfaces for the confirmed-profile and shortlist services."""

from typing import Protocol

from .types import (
    ListingDecision,
    ListingId,
    OperationId,
    Principal,
    ProfileId,
    ProfileVersion,
    UserStatus,
    VersionId,
)


class ProfileStore(Protocol):
    def confirmed_profile(self, principal: Principal, profile_id: ProfileId) -> ProfileVersion: ...

    def confirm_profile(
        self, principal: Principal, profile: ProfileVersion, *,
        expected_version: VersionId | None, operation_id: OperationId,
    ) -> ProfileVersion: ...

    def delete_profile(
        self, principal: Principal, profile_id: ProfileId, *,
        expected_version: VersionId, operation_id: OperationId,
    ) -> None: ...


class DecisionStore(Protocol):
    def listing_decision(
        self, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
    ) -> ListingDecision: ...

    def set_status(
        self, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
        status: UserStatus, *, expected_revision: int, operation_id: OperationId,
    ) -> ListingDecision: ...
