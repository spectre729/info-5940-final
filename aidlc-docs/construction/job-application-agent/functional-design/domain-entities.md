# U01 entities and relationships

Functional Design baseline, December 13. IDs below are opaque and scoped to the authenticated local user.

| Entity | Key relationships and invariants |
|---|---|
| Source evidence | Immutable source ID and excerpt/span. Resume claims and listing citations refer to evidence. Preserve provenance when the student edits a claim. |
| Profile draft and confirmed version | One draft can reference several resumes. A review decision accepts, corrects or rejects a proposal. A confirmed version freezes usable claims and preferences. |
| Listing and student decision | One stable listing can recur across scans. A decision belongs to the student and listing, and survives new observations. |
| Scan run and source outcome | Each run captures one confirmed version. Each source records its own state, timestamp and success watermark. Runs reference listings through observations. |
| Explanation | Identifies a listing, profile version, confirmed claim IDs and listing citations. Carries gaps, unknowns and validation outcome. |
| Bullet arrangement | Proposed or accepted order references a listing, profile version and existing bullet IDs. Acceptance is distinct from generating a proposal. |
| Delivery attempt | References the run, consent version and recipient reference. Track the in-app result independently of the transport attempt. |
| Backup, deletion and audit | A backup manifest records integrity, key reference and deletion generation. Audit records use IDs and redacted event metadata. Private text and keys stay outside generic logs. |

On a concurrent write, compare the expected revision before committing. On a profile change, preserve old evidence provenance and prevent previous explanations or bullet proposals from appearing current. On recovery, validate saved decisions and enforce later deletions before exposing restored data.

## Local review allowance

Proposed Windows-only record, separate from candidate data and backups. One immutable authorization ID binds a single run to four named [attempt slots](business-rules.md#live-review-limits). Each slot has a provider, purpose, opaque operation ID and state. Persist transitions from unused to reserved and then succeeded, failed or uncertain. Reserved and terminal attempts all count once. Store no payload, credential, email or full URL. Determine the remaining counts from the ledger, never the browser or a new profile. An unused slot can be locked without claiming a request occurred.

Reuse the existing listing ID, decision revision, profile version and source observations. Applied is an explicit student decision. Neither clicking a link nor receiving a fit changes it. No production schema migration is proposed.

## Discover inputs and results

SearchOptions is an immutable, request-scoped value containing up to 120 characters of role keywords and up to 100 characters of location. It carries no provider endpoint, budget or profile overwrite. Sample records use fixture provenance, stable identities, claim evidence IDs, shared terms and the existing card and status revision contract. The protected report remains separate from transient Windows sample cards. No new database migration or durable quota key.
