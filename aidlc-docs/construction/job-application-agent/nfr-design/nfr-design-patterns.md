# Failure, security and verification design

Bind private records to the authenticated local principal. Validate ownership, CSRF, field lengths, evidence references and expected revision before writes. Store data and uploads inside one encrypted boundary. Use a transactional outbox and a protected audit receipt for critical mutations; on uncertain completion reconcile by operation ID before publishing success. Provide safe errors with redacted correlation IDs. Keep 90 days of protected security logs and signal repeated authentication failures.

Deduplicate concurrent scans using persisted run identity and restore interrupted state on startup. Keep prior successful source watermarks after partial failure. Preserve save/hide decisions across repeats and keep delivery outcome separate from scan success. Recheck consent before transport. Prefer one digest entry per prior confirmed delivery of the same unchanged listing; submit this default for team review.

Restore with email disabled even when the backup contains enabled preferences. The recovered recipient remains available for review, and sending requires fresh opt-in. Classify message or credential encoding failures before submission as failed attempts so they cannot suppress future listings as uncertain sends.

For G1 review, use GitHub Actions on pull requests with locked installation, dependency scan, pytest and Hypothesis. Cover freshness boundaries, persistence round trips, stale revisions and concurrent scan triggers. Deploy locally from a reviewed revision. Before a schema change take a verified backup; on failure stop writes, restore the compatible application and schema, reconcile later deletions and rerun the synthetic smoke test. During an incident Don records scope and decision, Dennis isolates and restores, and a second teammate verifies the outcome.

## One-run dispatch control

Proposed controls for the [Windows amendment](../../plans/job-application-agent-code-generation-plan.md#b6-windows-live-review).

- Provision a single authorization once, separately from app startup. Keep a protected append-only sequence outside the checkout, temporary preview and restorable application database. Bind the authorization to the Windows installation. Check sequence and integrity against an independently protected high-water mark. No automatic initialization, reset, refund or replacement on missing state, rollback, expiry, profile deletion, credential change or reinstall.
- Authenticate and validate the manual request, consume its nonce and acquire one durable run under an interprocess lock. Reject a second request or return the same receipt without new work. Authorize only the four [named slots](../functional-design/business-rules.md#live-review-limits) for that run. Recheck policy, slot uniqueness, provider and total bounds at the final transport boundary. Persist and flush the debit and protected receipt before I/O. If any durable write or reconciliation fails, stop. Treat an unresolved reservation as spent. Never replay it.
- Only the initiating request may drive dispatch. Disable worker scheduling, repeat attempts, redirect following, ambient proxy credentials, automatic provider health checks and network-capable fallbacks. Reject unauthorized methods, hosts, paths, model tasks and duplicate sends server-side. Use local status reads only. Cancel unstarted work on disconnect and never resume on restart.
- Separate confirmed request outcomes from uncertain debits. Return only safe status codes and counters. Sanitize provider errors, query strings, headers, response echoes and tracebacks before logging, storage or display. Keep HTTP client debug logging and network captures off. Do not collect screenshots of credentials or sensitive inputs. Use fake credentials and temporary test ledgers in automated tests.

## Discover redesign

Preserve the server-side admission check even if an interface control is bypassed. The confirmed keywords and location live in the pending Windows ticket on the server. A modified run body fails validation, and a stale, wrong-session or reused ticket cannot dispatch. The local sample endpoint has no access to a transport. Developer Settings reads aggregate activity without querying provider accounts.
