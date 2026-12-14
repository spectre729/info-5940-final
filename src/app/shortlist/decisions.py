"""C07. Map recurring evidence to stable IDs and delegate explicit changes to B1."""

import sqlite3
from dataclasses import dataclass

from app.contracts.types import (
    AppError, ErrorCode, ListingDecision, ListingId, OperationId, Principal, ProfileId, UserStatus,
)
from app.discovery.sources import Posting
from app.foundation.storage import Store
from app.model_gateway.validation import identifier
from app.shortlist.ranking import posting_time


@dataclass(frozen=True)
class Observation:
    posting: Posting
    stale: bool = False


def merge_observations(
    db: sqlite3.Connection, profile_id: ProfileId, items: list[Observation],
) -> tuple[dict[ListingId, Observation], dict[str, ListingId]]:
    """Stage aliases in memory. Only the atomic result publication writes them."""
    merged: dict[ListingId, Observation] = {}
    aliases: dict[str, ListingId] = {}

    def lookup(alias: str) -> ListingId | None:
        if alias in aliases:
            return aliases[alias]
        row = db.execute("SELECT listing_id FROM discovery_keys WHERE profile_id=? AND alias=?",
                         (profile_id, alias)).fetchone()
        return ListingId(row[0]) if row else None

    for observation in items:
        posting = observation.posting
        primary, fallback = posting.listing_id, posting.fallback_id
        # Distinct requisitions can share a generic title and an employer landing page.
        known = lookup(primary)
        key = known or primary
        fallback_owner = lookup(fallback)
        if known is None and primary != fallback and fallback_owner == fallback:
            # A previously unidentified listing can acquire a source ID. Associate only
            # the first such ID with its existing fallback decision.
            claimed = any(v == fallback and k != fallback for k, v in aliases.items())
            if not claimed and not db.execute(
                "SELECT 1 FROM discovery_keys WHERE profile_id=? AND listing_id=? AND alias<>?",
                (profile_id, fallback, fallback),
            ).fetchone():
                key = fallback
        aliases[primary] = key
        if fallback_owner is None:
            aliases[fallback] = key
        previous = merged.get(key)
        if not previous or previous.stale and not observation.stale:
            merged[key] = observation
        elif previous.stale == observation.stale:
            old = previous.posting
            selected = posting if posting.fetched_at > old.fetched_at else old
            if old.conflicting_time or posting.conflicting_time or (
                old.posted and posting.posted and posting_time(old) != posting_time(posting)
            ):
                selected = selected.model_copy(update={"conflicting_time": True})
            merged[key] = Observation(selected, observation.stale)
    return merged, aliases


def read_status(db: sqlite3.Connection, profile_id: ProfileId, listing_id: ListingId) -> ListingDecision | None:
    row = db.execute("SELECT status, revision FROM listing_decisions WHERE profile_id=? AND listing_id=?",
                     (profile_id, listing_id)).fetchone()
    return ListingDecision(listing_id, UserStatus(row[0]), row[1], profile_id) if row else None


class Decisions:
    def __init__(self, store: Store):
        self.store = store

    def set_status(
        self, principal: Principal, profile_id: ProfileId, listing_id: ListingId,
        status: UserStatus, *, expected_revision: int, operation_id: OperationId,
    ) -> ListingDecision:
        for value in (principal.id, profile_id, listing_id, operation_id):
            identifier(value)
        with self.store.profile_transaction(principal, profile_id) as (db, _):
            if not db.execute("SELECT 1 FROM discovery_keys WHERE profile_id=? AND listing_id=?",
                              (profile_id, listing_id)).fetchone():
                raise AppError(ErrorCode.NOT_FOUND)
        return self.store.set_status(principal, profile_id, listing_id, status,
                                     expected_revision=expected_revision, operation_id=operation_id)
