"""Fixed evidence excerpts from the fictional Jordan Park demo resume."""

from app.contracts.types import ClaimId, ConfirmedClaim, Evidence, EvidenceId, ProfileId, ProfileVersion, VersionId

CLAIMS = (
    "Built the React UI and GraphQL mutations in TypeScript.",
    "Built a shared React form library with accessible controls, validation, and Playwright coverage.",
    "Built an approvals product with React, Node.js, and PostgreSQL.",
    "Moved notification work into a Redis-backed queue with idempotent jobs and retry limits.",
    "Wrote the rollout plan, defined success metrics with Product, and reviewed early usage with Design and Support.",
)
JORDAN = ProfileVersion(
    ProfileId("jordan-park"), VersionId("jordan-resume-v1"),
    tuple(ConfirmedClaim(ClaimId(f"jordan-claim-{index}"), text,
                         (Evidence(EvidenceId(f"jordan-evidence-{index}"), "Jordan Park fictional resume", text),))
          for index, text in enumerate(CLAIMS)),
    (("Role", "Senior Product Engineer"),),
)
ASHBY_SKILLS = ("TypeScript", "React", "GraphQL", "Node.js", "Postgres", "PostgreSQL", "Redis", "Playwright")
