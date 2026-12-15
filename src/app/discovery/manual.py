"""User-directed search. Sample matches never need a model or provider."""
import re
from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.contracts.types import ProfileVersion
from app.discovery.sources import Posting
from app.shortlist.explanations import Support, validated_listing


class SearchOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, str_strip_whitespace=True)
    keywords: str = Field(default="", max_length=120, pattern=r"^[\w .+#-]*$")
    location: str = Field(default="", max_length=100, pattern=r"^[\w .,'-]*$")

    @field_validator("keywords", "location")
    @classmethod
    def meaningful(cls, value):
        if value and not any(c.isalnum() for c in value):
            raise ValueError("Enter a role or location.")
        return value

    def matches(self, job: Posting) -> bool:
        haystack = f"{job.title} {job.employer} {job.text}".casefold()
        return (all(word in haystack for word in self.keywords.casefold().split())
                and self.location.casefold() in job.location.casefold())


def sample_jobs(now: datetime) -> tuple[Posting, ...]:
    """Fixed fictional records with stable IDs and relative posting dates."""
    records = (
        ("Product Data Analyst", "Orbit Labs", "New York, NY", "hybrid",
         "Use Python and SQL to understand customer journeys. Partner with product teams to plan experiments and measure adoption.", 2),
        ("Growth Analyst", "Bloom Studio", "San Francisco, CA", "remote",
         "Explore user engagement with SQL and Tableau. Share weekly insights with our growth team.", 5),
        ("Business Intelligence Analyst", "Cascade", "Seattle, WA", "onsite",
         "Build Tableau reports and SQL models for operations teams.", 9),
        ("Junior Data Scientist", "Prism Health", "Boston, MA", "hybrid",
         "Use Python to explore healthcare data and validate research findings.", 26),
        ("Analytics Associate", "Northstar", "Chicago, IL", "unknown",
         "Maintain inventory reports using SQL and communicate trends to regional managers.", 80),
        ("Data Analyst Intern", "Tandem", "Austin, TX", "remote",
         "Collaborate with engineers to measure product usage using Python.", None),
        ("Accounting Assistant", "Example Finance", "Ithaca, NY", "unknown",
         "Accounting certification required.", None),
    )
    return tuple(Posting(source="fixture", source_id=f"sample-{i}", title=title, employer=company,
                         location=city, work_arrangement=work, text=text, fetched_at=now,
                         posted=(now - timedelta(hours=hours)).isoformat() if hours else None)
                 for i, (title, company, city, work, text, hours) in enumerate(records))


def sample_support(profile: ProfileVersion, job: Posting) -> Support:
    detail = validated_listing(job.listing_id, job).details[0]
    citations = []
    for claim in profile.claims:
        for term in ("Python", "SQL", "Tableau", "research", "design", "accounting", "analytics"):
            token = re.compile(r"(?<![\w+#])" + term + r"(?![\w+#])", re.I)
            if token.search(claim.text) and token.search(detail):
                citations.append((claim.id, tuple(e.id for e in claim.evidence), detail, term))
                break
        if len(citations) == 3:
            break
    return Support(status="supported" if citations else "no_match",
                   citations=tuple(citations), unknowns=("work authorization",))
