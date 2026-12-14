"""Review and persist job-specific orders of original confirmed resume bullets."""

import json
from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from time import monotonic
from uuid import uuid4

from app.contracts.types import (
    AppError, ConfirmedClaim, ErrorCode, ListingId, OperationId, Principal, ProfileId, VersionId,
)
from app.foundation.audit import AuditEvent
from app.foundation.storage import Store
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Arrangement, Listing, Order, eligible_bullets, identifier, require


@dataclass(frozen=True, slots=True)
class Preview:
    id: str
    order: Arrangement
    bullets: tuple[ConfirmedClaim, ...]


@dataclass(frozen=True, slots=True)
class _Pending:
    owner: Principal
    preview: Preview
    previous_id: str | None
    expires: float


def _saved(db, profile_id, listing_id):
    return db.execute(
        "SELECT proposal_id, version, claim_ids FROM bullet_arrangements "
        "WHERE profile_id = ? AND listing_id = ?", (profile_id, listing_id),
    ).fetchone()


def _check_revision(db, order: Arrangement, version: VersionId, previous_id: str | None) -> None:
    row = _saved(db, order.profile_id, order.listing_id)
    if version != order.version or (row[0] if row else None) != previous_id:
        raise AppError(ErrorCode.CONFLICT)


class BulletService:
    """One instance per local app. B4 supplies the authorized selected Listing."""

    def __init__(self, store: Store, gateway: ModelGateway):
        self.store = store
        self.gateway = gateway
        self._pending: OrderedDict[str, _Pending] = OrderedDict()
        self._lock = RLock()

    def saved(self, principal: Principal, profile_id: ProfileId, listing_id: ListingId) -> Arrangement | None:
        """Keep the captured version so callers can distinguish historical orders."""
        identifier(profile_id)
        identifier(listing_id)
        current = self.store.confirmed_profile(principal, profile_id)
        with self.store.profile_transaction(principal, profile_id) as (db, version):
            if current.id != version:
                raise AppError(ErrorCode.CONFLICT)
            row = _saved(db, profile_id, listing_id)
        if row is None:
            return None
        try:
            identifier(row[1])
            require(isinstance(row[2], str) and len(row[2]) <= 131_072)
            ids = tuple(Order(claim_ids=json.loads(row[2])).claim_ids)
            require(len(set(ids)) == len(ids))
            if row[1] == current.id:
                require(set(ids) <= eligible_bullets(current).keys())
        except (ValueError, RecursionError, AppError):
            raise AppError(ErrorCode.UNAVAILABLE) from None
        return Arrangement(listing_id, profile_id, VersionId(row[1]), ids)

    async def propose(self, principal: Principal, profile_id: ProfileId, listing: Listing) -> Preview:
        identifier(profile_id)
        require(isinstance(listing, Listing))
        profile = self.store.confirmed_profile(principal, profile_id)
        with self.store.profile_transaction(principal, profile_id) as (db, version):
            if profile.id != version:
                raise AppError(ErrorCode.CONFLICT)
            previous = _saved(db, profile_id, listing.id)
        order = await self.gateway.arrange(profile, listing)
        eligible = eligible_bullets(profile)
        require(isinstance(order, Arrangement) and order.profile_id == profile_id
                and order.version == profile.id and order.listing_id == listing.id)
        require(len(set(order.claim_ids)) == len(order.claim_ids) and set(order.claim_ids) <= eligible.keys())
        preview = Preview(uuid4().hex, order, tuple(eligible[key] for key in order.claim_ids))
        previous_id = previous[0] if previous else None
        with self._lock:
            # Do not expose an obsolete preview after a slow external call.
            with self.store.profile_transaction(principal, profile_id) as (db, version):
                _check_revision(db, order, version, previous_id)
            if len(self._pending) >= 256:
                self._pending.popitem(last=False)
            self._pending[preview.id] = _Pending(principal, preview, previous_id, monotonic() + 900)
        return preview

    def decide(self, principal: Principal, proposal_id: str, *, accept: bool) -> None:
        """Consume the server-held preview. A rejected order never changes saved data."""
        identifier(proposal_id)
        if type(accept) is not bool:
            raise AppError(ErrorCode.VALIDATION)
        with self._lock:
            pending = self._pending.get(proposal_id)
            if pending is None:
                raise AppError(ErrorCode.NOT_FOUND)
            if pending.owner != principal:
                raise AppError(ErrorCode.FORBIDDEN)
            if monotonic() >= pending.expires:
                del self._pending[proposal_id]
                raise AppError(ErrorCode.CONFLICT)
            if accept:
                self._accept(principal, pending)
            else:
                order = pending.preview.order
                with self.store.profile_transaction(principal, order.profile_id) as (_, version):
                    if version != order.version:
                        del self._pending[proposal_id]
                        raise AppError(ErrorCode.CONFLICT)
            del self._pending[proposal_id]

    def _accept(self, principal: Principal, pending: _Pending) -> None:
        preview = pending.preview
        order = preview.order
        current = self.store.confirmed_profile(principal, order.profile_id)
        if current.id != order.version:
            raise AppError(ErrorCode.CONFLICT)
        eligible = eligible_bullets(current)
        if any(eligible.get(b.id) != b for b in preview.bullets):
            raise AppError(ErrorCode.CONFLICT)

        def check(db):
            version, _ = self.store.require_profile(db, principal, order.profile_id)
            _check_revision(db, order, version, pending.previous_id)

        def apply(db):
            db.execute(
                "INSERT INTO bullet_arrangements(profile_id, listing_id, version, proposal_id, claim_ids) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(profile_id, listing_id) DO UPDATE SET "
                "version=excluded.version, proposal_id=excluded.proposal_id, claim_ids=excluded.claim_ids",
                (order.profile_id, order.listing_id, order.version, preview.id, json.dumps(order.claim_ids)),
            )

        event = AuditEvent(OperationId(preview.id), principal.id, "accept_arrangement",
                           order.profile_id, order.version)
        self.store.audited_mutation(event, (order.listing_id, order.claim_ids, pending.previous_id), check, apply)
