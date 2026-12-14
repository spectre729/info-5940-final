"""B4 interface to B2. Preserve the exact citations for Alyssa's fit and evidence review."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.contracts.types import ListingId, ProfileVersion
from app.discovery.sources import Posting
from app.model_gateway.client import ModelGateway
from app.model_gateway.validation import Listing, require


class Support(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    status: Literal["supported", "no_match", "unavailable", "excluded"]
    # Each tuple carries the confirmed claim ID, original evidence IDs, listing detail and shared term.
    citations: tuple[tuple[str, tuple[str, ...], str, str], ...] = ()
    unconfirmed: tuple[str, ...] = ()
    unknowns: tuple[str, ...] = ()


def validated_listing(key: ListingId, job: Posting) -> Listing:
    """Use the same canonical ID and verbatim evidence for fit and bullet proposals."""
    details = tuple(job.text[i:i + 4000] for i in range(0, len(job.text), 4000)
                    if job.text[i:i + 4000].strip())
    return Listing(key, details)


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
