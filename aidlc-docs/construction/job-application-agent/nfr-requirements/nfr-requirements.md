# U01 quality targets for G1 review

Use two synthetic resumes and 25 listings as the reference workload. On an already running local server display the saved shortlist within two seconds on 19 of 20 measured opens. Record laptop, fixture revision and timings. These proposed targets await shared review and measurement.

Apply NFR-01–09 and SEC-REQ-01–08 from the [approved requirements](../../../inception/requirements/requirements.md). Demonstrate a keyboard-only flow, single active scan across concurrent triggers, restart-safe saved decisions, independent per-source status and a visible partial result. Keep the approved dependency timeouts and retry policy. Use the P4 checklist to record observed outcomes separately from expected outcomes.

Backup acceptance is RPO ≤24 hours during active use and RTO ≤4 hours. Use the exact-backup two-profile deletion drill in [Dennis’s handoff](../../../inception/plans/prototype-team-handoff.md#proposed-recovery-drill). Lost deletion evidence, corrupt snapshots and missing keys must keep private data inaccessible.

## Windows review acceptance conditions

Proposed, scoped to [Step 7](../../plans/job-application-agent-code-generation-plan.md#b6-windows-live-review). Keep 15-second source and 45-second model bounds, two concurrent operations at most per phase, and **zero retries**. Enforce the four-attempt limit across concurrent tabs, processes, interruptions, restored application state and restarts. Require zero requests before a manual confirmation. Preserve existing security and recovery requirements. Block live mode when platform protections or free-only access cannot be established.

Use isolated transports and generated action sequences for automated checks. Compare observed dispatches with a four-slot reference model. Test durable round trips, duplicate submissions, failures at each write boundary and rollback detection. Live observations are separate from synthetic evidence, the 25-listing benchmark and formal T1.

## Discover redesign

Verify that empty and filtered sample searches stay local, canceled or altered live requests do not dispatch, explicit Applied survives a reload and technical usage is visible only in Settings. Validate keyboard and narrow-screen behavior, secret protection, exact original links and locked-state sample access. The [current cumulative ceiling](../infrastructure-design/academic-demo-amendment.md#second-manual-review-amendment) supersedes the original allocation.
