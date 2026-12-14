# U01 quality targets for G1 review

Use two synthetic resumes and 25 listings as the reference workload. On an already running local server display the saved shortlist within two seconds on 19 of 20 measured opens. Record laptop, fixture revision and timings. These proposed targets await shared review and measurement.

Apply NFR-01–09 and SEC-REQ-01–08 from the [approved requirements](../../../inception/requirements/requirements.md). Demonstrate a keyboard-only flow, single active scan across concurrent triggers, restart-safe saved decisions, independent per-source status and a visible partial result. Keep the approved dependency timeouts and retry policy. Use the P4 checklist to record observed outcomes separately from expected outcomes.

Backup acceptance is RPO ≤24 hours during active use and RTO ≤4 hours. Use the exact-backup two-profile deletion drill in [Dennis’s handoff](../../../inception/plans/prototype-team-handoff.md#proposed-recovery-drill). Lost deletion evidence, corrupt snapshots and missing keys must keep private data inaccessible.
