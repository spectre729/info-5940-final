"""B4 interface to B2. Preserve the exact citations for Alyssa's fit and evidence review."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.contracts.types import ListingId, ProfileVersion
from app.discovery.sources import Posting
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Listing, require


class Support(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    status: Literal["supported", "local_match", "no_match", "unavailable", "excluded", "unevaluated"]
    # Each tuple carries the confirmed claim ID, original evidence IDs, listing detail and shared term.
    citations: tuple[tuple[str, tuple[str, ...], str, str], ...] = ()
    unconfirmed: tuple[str, ...] = ()
    unknowns: tuple[str, ...] = ()


_TOKEN_CHAR = re.compile(r"[\w+#]")


def validated_listing(key: ListingId, job: Posting) -> Listing:
    """Use the same canonical ID and verbatim evidence for fit and bullet proposals."""
    text = job.text
    start = 0
    details = []
    while start < len(text):
        end = min(start + 4000, len(text))
        # Match B2's whole-token rule. Never manufacture a boundary within C++,
        # C# or another identifier. An oversized token cannot be cited safely.
        if end < len(text) and _TOKEN_CHAR.fullmatch(text[end]):
            while end > start and _TOKEN_CHAR.fullmatch(text[end - 1]):
                end -= 1
        require(end > start)
        if text[start:end].strip():
            details.append(text[start:end])
        start = end
    return Listing(key, tuple(details))


async def explain(gateway: ModelGateway, profile: ProfileVersion, key: ListingId, job: Posting) -> Support:
    if job.eligibility == "ineligible":
        return Support(status="excluded")
    listing = validated_listing(key, job)
    result = await gateway.explain(profile, listing)
    if result is None:
        return Support(status="no_match")
    require(result.is_current(profile) and result.listing_id == key and bool(result.matches))
    citations = []
    for match in result.matches:
        require(match.claim in profile.claims and match.detail in listing.details)
        citations.append((match.claim.id, tuple(e.id for e in match.claim.evidence),
                          match.detail, match.shared_term))
    return Support(status="supported", citations=tuple(citations),
                   unconfirmed=result.unconfirmed_requirements, unknowns=result.unknowns)
