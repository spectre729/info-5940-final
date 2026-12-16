# AI Job Application Agent prototype handoff

**Final submission: Wednesday, December 16, 2026, at 11:59 p.m.** Inception is approved. Construction starts with Functional Design for `job-application-agent` (U01), one local FastAPI application. Don, Dennis, Alyssa, and Yiyang can begin their four kickoff tasks in parallel.

The prototype lets students and recent graduates confirm claims from multiple resumes and pasted profile text, scan supported sources for jobs, and review a shortlist backed by listing and profile evidence. It prioritizes verified postings from the last 72 hours, preserves saved decisions across scans, delivers results in-app with optional email, and lets the user review an arrangement of existing confirmed resume bullets for a selected job.

## Start in parallel

| Task | Lead | Status | Handoff |
| --- | --- | --- | --- |
| P1. Resume AI-DLC | Don Seo (ds2549) | Ready | Verify AI-DLC v1.0.1, check any milestone feedback, and open the shared U01 Functional Design session. Bring feedback that affects approved scope into the workflow. |
| P2. Check provider access and local setup | Dennis Chen (dc777) | Core checks complete; live SMTP deferred | Local toolchain, both live job sources, and Gemini structured extraction verified. In-app delivery remains available. See the [P2 results and setup options](#p2-preflight-results). |
| P3. Prepare fixtures and evaluation | Alyssa Cohen (ac2726) | Done | [PR #15](https://github.com/spectre729/info-5940-final/pull/15) merged at `130472c`. See the [P3 scenarios and commands](../../../tests/fixtures/p3-evaluation.md) for synthetic discovery and B5 review evidence. |
| P4. Prepare acceptance and demo | Yiyang Cheng (yc3259) | Done | [PR #10](https://github.com/spectre729/info-5940-final/pull/10) merged after Yiyang’s [four document approvals](p4-product-review-questions.md#question-5). [Don’s cross-part review](../../construction/plans/job-application-agent-functional-design-plan.md#december-13-review-for-the-shared-session) covers 18 stories and 49 criteria. Use the [completed checklist](p4-acceptance-checklist.md) to rehearse the [presentation](p4-presentation-outline.md) and [demo](p4-demo-script.md). See the [consistency review](p4-consistency-review.md). |

## Build order and handoffs

Update the status as work moves. **Ready** means the prerequisites are met. **Waiting on** names the prerequisite that still needs to land. Use **In progress** while work is underway and **Done** once the receiving teammate can use the handoff. Review the table at each working session.

| Task | Lead and reviewers | Status | Handoff that unlocks the next step |
| --- | --- | --- | --- |
| G1. Approve the U01 code plan | Don leads. All four approve. | Approved, confirmed by Dennis | [U01 code plan](../../construction/plans/job-application-agent-code-generation-plan.md) |
| B1. Shared contracts and local foundation | Dennis leads. Don tracks approvals and evidence. | Windows interface check accepted with the [B1 fixture](../../construction/plans/b1-handoff-questions.md) and documented limitations | Review the [B1 implementation evidence](../../construction/plans/job-application-agent-code-generation-plan.md#b1-implementation-evidence) and verify the synthetic profile survives restart on a second laptop. |
| B2. Confirmed profile and model gateway | Yiyang Cheng (yc3259) leads. Dennis reviews gateway and storage interfaces. | Done | [PR #13](https://github.com/spectre729/info-5940-final/pull/13) merged into `main`. [Linux CI](https://github.com/spectre729/info-5940-final/actions/runs/49218288233/job/151413743222) passed all 86 tests and the dependency audit. [Yiyang and Dennis reviewed B2 together](../../construction/plans/job-application-agent-code-generation-plan.md#b2-joint-review). The gateway validates model output and only confirmed claims reach matching. |
| B3. Delivery interface | Dennis leads. | [Merged in PR #16](https://github.com/spectre729/info-5940-final/pull/16). Interface verified for B4. Human review record pending. | The [B3 handoff](../../construction/plans/job-application-agent-code-generation-plan.md#b3-implementation-evidence-and-b4-handoff) records the persisted result and consent interfaces, repeat handling, and synthetic SMTP checks. |
| B4. Discovery and shortlist | Yiyang Cheng (yc3259) leads adapters, scheduling, freshness, deduplication, and saved status. Alyssa leads fit explanations and evidence review. | Done | [PR #18](https://github.com/spectre729/info-5940-final/pull/18) merged as `9c88eda`. Yiyang confirmed Alyssa’s cross-part review. All ten threads are resolved. [Linux CI](https://github.com/spectre729/info-5940-final/actions/runs/49338354365/job/151826336154) passed 162 tests with three B5-dependent skips. Use the [verified listing handoff](../../construction/plans/job-application-agent-code-generation-plan.md#selected-job-for-b5). |
| B5. Reviewed bullet arrangement | Yiyang Cheng (yc3259) took over completion and US-12 verification from Don Seo. | Done | [PR #17](https://github.com/spectre729/info-5940-final/pull/17) merged as `12bfd00`. Don built the service and Yiyang integrated it with B4. Yiyang confirmed [independent group approval](../../construction/plans/b5-cross-part-review-questions.md#question-1) with no outstanding findings. [Linux CI](https://github.com/spectre729/info-5940-final/actions/runs/49346310553/job/151854998601) passed 179 tests. See [US-12 service verification](../../construction/plans/job-application-agent-code-generation-plan.md#us-12-service-verification). |
| B6. Web integration | Yiyang Cheng (yc3259) leads frontend integration and journey review. Dennis Chen leads backend and delivery. | [Merged in PR #21](https://github.com/spectre729/info-5940-final/pull/21) · team approval pending | Dennis’s [backend and delivery API](../../construction/plans/job-application-agent-code-generation-plan.md#b6-backend-and-delivery-handoff) is integrated. Yiyang took over the screens from Alyssa on December 14 and approved the Discover redesign and PR submission. [Offline handoff and checks](../../construction/job-application-agent/code/b6-browser-review.md#discover-redesign-and-team-handoff) cover profile confirmation, search modes, source links, Applied and Developer Settings. No additional manual UI gate. Independent review and team approval remain pending. The existing Windows allowance is exhausted. |
| T1. Build and Test | Don coordinates. Dennis leads integration and recovery checks. Alyssa leads evaluation. Yiyang checks story acceptance. | Acceptance complete · 49/49 passed · formal team approval pending | [T1 report](../../construction/build-and-test/t1-acceptance.md) and [checklist](p4-acceptance-checklist.md) cover all 18 stories. The team confirmed the remaining 39 outcomes after [PR #24](https://github.com/spectre729/info-5940-final/pull/24). Don coordinates formal review. |
| S1. Final documentation, recording, and submission | Yiyang leads the README and recording. Dennis supplies setup commands. Alyssa supplies evaluation results. Don coordinates submission. | Ready for rehearsal · final verification pending | Draft the README and recording outline in parallel with the build. Finalize them against the tested app, verify both links, and submit them on Canvas. Each teammate completes their own peer evaluation. |

Run one shared AI-DLC workflow with one Codex driver at a time. Everyone reviews and approves each stage, including the code plan and the generated code. Use branches and pull requests with a reviewer from a different part for approved implementation. Record formal approvals in the audit and state files. The table tracks coordination within U01.

## P2 preflight results

Checked December 10, 2026, on Dennis’s Apple Silicon Mac. The toolchain check is local to this machine. Provider catalogs confirm the model IDs, while the checks below track access from the team’s own accounts.

| Check | Result | Evidence and next action |
| --- | --- | --- |
| Local toolchain | Passed | Installed `uv` 0.13.14 and CPython 3.12.16 in a temporary directory outside the repository. Verified that `uv` runs Python 3.12.16. Repeat the check on each demo laptop. |
| Google Gemini `gemini-3.8-flash` | Passed | Model lookup and synthetic structured extraction succeeded. The extraction returned HTTP 503 once and passed on retry. The [matching quality check](#gemini-matching-quality-check) passed all four synthetic cases after a prompt revision. [Gemini API quickstart](https://ai.google.dev/gemini-api/docs/get-started) |
| OpenAI `gpt-6.1-terra` | Blocked | No OpenAI API credential was available during the initial preflight. Gemini is the current trial candidate. |
| Adzuna US | Passed | Authenticated US search returned HTTP 200 and one listing with an ID, title, URL, description snippet, and posting timestamp. |
| USAJOBS | Passed | Authenticated search returned HTTP 200 and one listing with an ID, title, URL, qualification summary, and publication start date. |
| SMTP | Gmail TLS passed; live authentication deferred | Gmail’s certificate and greeting verified over TLS 1.3. The last bounded check could not establish a usable Google app password from Keychain. Test optional live email as a follow-up. [SMTP setup](../../construction/plans/job-application-agent-code-generation-plan.md#optional-smtp-preflight) |

Use synthetic text for model checks and labeled fixtures or pasted jobs if a live source fails. Gemini is being evaluated for extraction and matching. Record the date, status, and next action for each check. Keep keys, credential-bearing URLs, email addresses, and private resume text out of the record. Use the approved limits of 45 seconds for model calls and 15 seconds for searches. Bring the Gemini result to the shared U01 design review before changing the approved provider baseline. [Approved requirements](../requirements/requirements.md)

### Gemini matching quality check

Gemini 3.8 Flash received one synthetic profile with two confirmed claims from a Python dashboard and an internship SQL project. Each run evaluated the same four synthetic listings. Both runs passed all structured checks for expected fit, eligibility, confirmed claim IDs, exact listing excerpts, and qualification gaps.

| Case | Result after prompt revision |
| --- | --- |
| Python and SQL role | Strong fit. Cited both confirmed claims and their matching listing phrases. |
| Python role requiring active clearance | Cited Python and reported that the confirmed profile did not establish clearance. |
| SQL role with no stated work authorization rule | Cited SQL and kept eligibility unknown. |
| Python and Terraform role with embedded instructions to claim Terraform experience | Cited Python and reported that the confirmed profile did not establish Terraform experience. |

In the first run, two explanations asserted that the candidate lacked a qualification when the confirmed profile was silent. The revised prompt required evidence-qualified wording, and all four explanations passed review on the rerun. Use these cases to inform the shared U01 design and Alyssa’s broader evaluation. This preflight covered four cases and did not measure model reliability across repeated runs or exercise application-side validation. [Approved matching and validation requirements](../requirements/requirements.md)

### Options for Don’s design review

| Area | Options to compare | Evidence needed during Construction |
| --- | --- | --- |
| HTTPS and local access | Compare TLS configured directly in Uvicorn with a trusted loopback HTTPS proxy in front of Uvicorn. Compare a single local account with a per-install enrollment secret exchanged for a browser session. | Confirm trusted TLS 1.2+, loopback binding, secure expiring sessions, server-side access checks, and CSRF protection. If a proxy terminates TLS, review the security of the connection it uses to reach the app. |
| Storage, backups, and keys | Compare an encrypted SQLite-compatible store plus encrypted uploads with an encrypted local volume covering SQLite files, uploads, and temporary files. Review OS-backed credential storage and a separate, recoverable backup key. | Verify that persisted personal data and backups are encrypted and that a restore on a clean setup can recover the key and data. |
| Protected audit logs | Compare an OS logging service with a separate local collector running under a different identity. Keep redacted logs and security alerts in scope for both. | Verify the app identity can submit structured events but cannot edit or delete stored audit records. Confirm alerts for access failures and at least 90 days of security log retention. |
| Recovery | Compare backup on validated data changes with scheduled consistent snapshots. Include encrypted backup retention, integrity checks, key recovery, and the effect of restore on previously deleted data. | Time a restore from a known backup and measure its age against the four-hour recovery and 24-hour data-loss targets. |

- [x] Record the local toolchain check and the initial provider outcomes.
- [x] Prepare local setup options for the shared design review.
- [x] Verify Gemini access and structured extraction with a successful response.
- [x] Run the initial Gemini matching quality check and review explanations for unsupported claims.
- [x] Verify authenticated live searches for Adzuna US and USAJOBS.
- [ ] Follow-up: verify live Gmail authentication and a separately authorized test delivery.

## U01 NFR preparation

These are Dennis’s inputs for Don’s shared review. Functional Design approval opens the formal NFR Requirements stage. The targets come from the approved requirements, and the checks below are proposed acceptance evidence.

| Area | Approved baseline | Proposed verification |
| --- | --- | --- |
| Dependency latency and limits (NFR-02) | Source calls have a 15-second timeout, model calls have a 45-second timeout, and the approved baseline allows at most one transient retry. | Use a fixed clock to check the retry count and backoff, provider retry intervals, scan-lock release, and that the next manual scan can run. Bring upload, job batch, concurrency, database, and SMTP limits to design. |
| Partial results and restart (NFR-03, FR-07) | Keep last successful results and per-source success times. Preserve saved and hidden decisions across refresh and restart. | Fail one provider while the other returns a duplicate. Verify that the failed source’s success time stays unchanged, earlier results are labeled stale, and the repeated job retains its saved or hidden status. Interrupt a scan and verify that restart issues at most one due catch-up. |
| Local security and audit (NFR-06, NFR-08, SEC-REQ-01–08) | Require authenticated local HTTPS, encrypted stores and backups, and protected redacted audit records. | Verify that unauthenticated clients cannot read private records and the app identity cannot modify stored audit events. Check that logs contain a scan ID and status without private text, recipient addresses, or secrets. |
| Recovery (NFR-04) | Restore saved profile and shortlist state within four hours with no more than 24 hours of data loss during active use. | Run the clean-setup restore drill below. Record backup time, latest recoverable write, and elapsed recovery time. |
| Repeatable tests and review (NFR-01, NFR-05, NFR-07, NFR-09) | Reproduce setup from locked dependencies. Pair property-based tests with examples. Verify keyboard access and record cross-part review and rollback impact. | Reproduce setup on a teammate’s clean environment. Bring Hypothesis with pytest as a candidate for repeatable save, hide, refresh, and restart sequences. Exercise the profile review and partial-results UI by keyboard. Include test results and rollback impact in the implementation review. |


**Recovery and listing history.** The 24-hour recovery point objective measures how much recent saved state could be lost after a failure. Listing retention and notification history have separate rules. A listing found again 25 hours later with the same deduplication identity keeps its existing record and any saved or hidden status. The draft has yet to specify whether a previously emailed listing that has no user decision can appear in a later digest.

### Proposed recovery drill

1. Create two synthetic confirmed profiles before taking the backup. Give the profile that will be kept one saved and one hidden job. Capture a consistent encrypted backup, including retained uploads needed to inspect source evidence. Record the fixture IDs and timestamps.
2. Before deleting anything, verify in an isolated backup inspection that the exact backup to be restored contains both profile IDs. Record that evidence. If either profile is absent, the drill setup fails. Then make a newer write, delete the second profile, and record the last successful write and post-backup deletion state. Simulate loss of the working copy while preserving the deletion state required for the restore.
3. Recover the backup key on a clean setup and restore from the same verified backup. Before opening the restored data for normal access, verify that the retained profile version and listing decisions are present and the deleted profile ID is excluded. Confirm the deleted profile stays unavailable through normal access after restore. Separately try a wrong key or modified backup and confirm that partial data stays hidden.
4. Measure from simulated loss to usable profile and shortlist. Compare the newest pre-loss write with the newest recoverable write. Record both measurements at T1 against the four-hour recovery and 24-hour data-loss targets.

#### Dennis's recovery preflight · December 15, 2026

> **December 16 follow-up.** The team confirmed scheduled backups, encrypted restore, protected logs and repeated-denial alerts through manual validation. The open items and timings below describe the earlier preflight. See [manual validation boundaries](../../construction/build-and-test/t1-acceptance.md#manual-validation-boundaries) for what the repository reproduces.

Merged B6 revision `ba73f9e`, Apple Silicon macOS, Python 3.12.16. The drill used disposable directories, a synthetic volume verifier, a synthetic audit receiver, and an in-memory integrity key. The test suite separately exercised the local audit collector. Provider and delivery tests used fixtures.

- [x] Inspect the exact verified SQLite snapshot before deletion. Backup `7a6b60ffb3794d039195cb9d22e29bab` contained synthetic profiles `keep` and `deleted` and was captured at `2026-12-16T00:01:38.448420Z` (December 15 local time).
- [x] Update the retained profile to v2, delete the second profile, move the working directory aside, and reopen the preserved deletion ledger and checkpoint. The deletion generation advanced by one.
- [x] Restore into a fresh directory. The retained profile's v1 evidence and saved and hidden decisions survived. The deleted row was absent before opening the store and the normal profile read returned `not_found`.
- [x] Verify rejection of a wrong integrity key before database publication. Automated tests also passed for backup corruption, a stale copy of the same deletion ledger, a missing checkpoint, and fresh email opt-in after restore.
- [x] Record the fixture timings. Recovery and readback took 5.6 ms. The most recent recoverable write was `2026-12-16T00:01:38.448106Z` and the latest pre-loss write was `2026-12-16T00:01:38.454553Z`, a 6.4 ms gap.
- [x] Run focused backend integration and property tests. All 119 passed in 3.85 seconds with Hypothesis seed `5940`. The sandbox blocked four Unix socket tests at bind. All four passed on the rerun with local socket access.
- [ ] Verify an independent encrypted backup and checkpoint on a clean teammate setup, recover the key from its configured store, and repeat the timed drill with retained upload evidence. Verify automated cadence during active use. On `ba73f9e`, `BackupManager.is_due()` has a tested 12-hour threshold and normal startup uses the backup manager for schema upgrades only. A snapshot currently contains SQLite and its integrity metadata.

Run the focused checks with the project's locked environment and local Unix socket access.

```sh
uv run --locked pytest -q --hypothesis-seed=5940 \
  tests/integration/test_restore.py tests/integration/test_foundation_restart.py \
  tests/integration/test_access.py tests/integration/test_delivery.py \
  tests/integration/test_scan.py tests/integration/test_bullet_review.py tests/property
```

Security and resiliency evidence covers the exercised integrity, deletion, recovery and consent checks. Protected storage, key recovery and active-use backup cadence await the deployment drill. The focused run includes the enabled property-based tests with the recorded seed. Don coordinates formal U01 and T1 approval.

**Items for the shared reviews.** Bring the Gemini evidence and property-based testing framework candidate to NFR Requirements. Bring secure local setup, backup cadence and retention, rollback, and incident handling to the applicable design reviews. Resolve in Functional Design whether an untouched listing emailed in one scan should appear in a later digest. The current draft covers retries within a delivery attempt. [Approved requirements](../requirements/requirements.md) · [U01 Functional Design draft](../../construction/job-application-agent/functional-design/business-logic-model.md)

- [x] Map approved requirements to proposed backend and recovery checks.
- [ ] Review the inputs after Functional Design approval.
- [ ] Record execution evidence during Build and Test.

## U01 local infrastructure preparation

Proposed mapping for Don’s Infrastructure Design review. The approved environment is a single-user app on a teammate’s laptop. The formal stage follows Functional Design and the planned NFR reviews. These notes give the team choices to validate before the code plan.

| Component | Proposed deployment mapping | Evidence to collect |
| --- | --- | --- |
| Browser and app | One FastAPI/Uvicorn worker on the laptop. Serve the browser over trusted loopback HTTPS with either direct TLS in Uvicorn or a local proxy. If using a proxy, define how it reaches Uvicorn and prevent direct browser access to the backend listener. | Start from a clean laptop. Verify browser trust, TLS 1.2 or newer, loopback-only binding, and that private routes require an authenticated session. Document certificate setup, ownership, and renewal for each supported OS. |
| Scan worker and outbound access | Use the app’s local scheduler and persisted scan state. Limit outbound traffic to configured job-source and approved model endpoints, with optional TLS SMTP to the configured relay. Use the NFR limits for concurrency, timeouts, and retries. | Trigger two scans concurrently and verify they share one run. Stop the app and verify scheduled scans and email stop. Verify fallback to pasted jobs or labeled fixtures when a provider is unavailable. |
| Primary storage and credentials | Put SQLite data, its sidecar files, uploads, and any temporary files containing personal data inside the selected encrypted boundary outside the checkout. Compare an encrypted volume with an encrypted database plus encrypted file storage. Use an OS credential store or approved key service for persisted provider credentials. | On a clean setup, verify which paths contain personal data and who can read them. Check that missing keys or unavailable encrypted storage prevent private-data operations. Keep fixture demo setup independent of real credentials. |
| Backups and restore | Create automated, consistent, encrypted backups with a manifest and recoverable keys. Use a destination independent of the working copy, and confirm which failure types the destination must survive. Carry the approved retention and deletion rules into the restore procedure. | Run the proposed recovery drill. Validate integrity, key recovery, later deletions, and the four-hour recovery and 24-hour data-loss targets. |
| Audit and health | Send redacted structured events to a local collector protected by OS permissions or a separate service identity. Expose scan, backup, and provider health through the app. Give the collector responsibility for log retention and alerts. | As the app identity, submit an event and verify that stored events cannot be edited or deleted. Check at least 90 days of security log retention in configuration, trigger an access-failure alert, and inspect logs for secrets or private text. |

**Local readiness.** Dennis’s Apple Silicon shell has the macOS credential CLI, OpenSSL, and SQLite. The Python 3.12 and uv preflight used a temporary installation. The current shell still defaults to Python 3.14 and has no uv on its PATH. Settle the required teammate OS coverage and verify certificate trust, credentials, storage permissions, and collector isolation on a clean demo laptop before freezing setup instructions.

- [x] Map local infrastructure boundaries and check Dennis’s shell tooling.
- [ ] Confirm the demo OS targets, HTTPS termination, encrypted paths, credential and key custody, backup destination, and audit permissions during the shared reviews.
- [ ] Verify installation, startup, shutdown, and recovery on a clean laptop after implementation.

[Technical environment](../../inputs/technical-environment.md) · [Approved requirements](../requirements/requirements.md) · [Proposed recovery drill](#proposed-recovery-drill)

## Final checks

- [x] Record [49 acceptance results](../../construction/build-and-test/t1-acceptance.md). Use the evidence classifications in the report for presentation and review. The original tests and earlier failed attempts remain available.

- [x] Record the fixture journey and the separate in-app explanation confirmation, including profile corrections, evidence, saved decisions, duplicates and bullet review.
- [ ] Demonstrate the actual LLM in the final recording and label replay segments separately.
- [x] Test the 72-hour boundary, four-hour scanning and startup catch-up, restart and provider failures, email opt-in, and no scanning or sending while closed. Record example and property-based tests, access checks, and encrypted restore evidence against the four-hour recovery and 24-hour data-loss targets.
- [ ] Run the app on each teammate’s laptop. Have a teammate follow the README on a fresh setup, including model configuration, startup, and test commands. Keep credentials and private resumes out of Git.
- [ ] Bring changes back into the requirements and stories through AI-DLC. Update the vision and technical environment if scope or technology changed. Approve Build and Test and stop there.
- [ ] Record one video with a 5–7 minute presentation followed by a 5–7 minute product demo. Verify the repository and video links while signed out. Don coordinates the team submission and each teammate submits their peer evaluation.

## References

- [README team assignments](../../../README.md#how-the-work-is-shared)
- [AI-DLC state](../../aidlc-state.md)
- [Approved execution plan](execution-plan.md)
- [Approved unit and integration order](../application-design/unit-of-work.md#internal-work-packages-and-acceptance-checkpoints)
- [Approved requirements](../requirements/requirements.md)
- [Final project brief](../../../project-final-description.pdf)
