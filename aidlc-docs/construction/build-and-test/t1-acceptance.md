# T1 acceptance results

**49 of 49 criteria passed across 18 stories.** Yiyang Cheng (yc3259) relayed the team's confirmation on December 16, 2026. No acceptance criteria remain blocked. Don Seo coordinates the separate team decisions on generated code and Build and Test.

## Evidence summary

| Basis for the recorded pass | Count | Source |
|---|---:|---|
| Automated replay | 4 | Alyssa Cohen's [original observations](alyssa-t1.md#results-for-this-run) for US-08.3, US-09.2, US-09.3 and US-12.2 |
| Yiyang's follow-up confirmation | 6 | [PR #24 review](https://github.com/spectre729/info-5940-final/pull/24#pullrequestreview-6365527544) covering the six previously blocked observations |
| Team confirmation | 39 | [Confirmation and clarification](../../audit.md#u01-step-8--team-confirmation-of-all-acceptance-criteria) recorded after [PR #25](https://github.com/spectre729/info-5940-final/pull/25) |

These groups count each criterion once. The team confirmed the whole checklist. The first ten retain their original evidence classifications. The [P4 checklist](../../inception/plans/p4-acceptance-checklist.md) preserves the approved wording and persona coverage for P-01 (student) and P-02 (recent graduate).

The repository review used `5740f69`. The team did not specify a revision, machine or timestamp for each manual check. Alyssa's [fixture and environment record](alyssa-t1.md) identifies the replay inputs, clock and original 297-test rerun. [CI for that revision](https://github.com/spectre729/info-5940-final/actions/runs/49725276207) ran synthetic tests and the dependency audit. The browser journey ran separately. Those results do not establish live provider quality, delivery to a real inbox or deployment controls.

## Results by criterion

Every row has status **Pass**. The basis column identifies who or what established the outcome. The references identify related tests or implementation paths. They may cover only part of a team-confirmed result.

### Profile and discovery

| Criterion | Basis | Accepted behavior | Supporting record |
|---|---|---|---|
| US-01.1 | Team | Multiple resumes, pasted text and preferences produce sourced proposals pending confirmation. | [Profile tests][profile] |
| US-01.2 | Team | Unreadable, invalid or oversized imports offer safe feedback and a paste alternative. | [Import tests][profile], [HTTP tests][http] |
| US-02.1 | Team | Conflicts require a decision and survive editing. | [Confirmation properties][confirmed] |
| US-02.2 | Team | Only confirmed corrections enter matching. Source excerpts remain available. | [Profile tests][profile], [corrected replay][fixture] |
| US-03.1 | Team | Prior fits become stale after a version change. | [Scan tests][scan] |
| US-03.2 | Team | Abandoned or expired edits leave the confirmed version authoritative. | [Profile tests][profile] |
| US-04.1 | Team | Received evidence preserves source identity, attribution and timestamps. Adzuna excerpts are labeled as snippets. | [Adapter tests][scan], [posting UI][job] |
| US-04.2 | Team | Untrusted listing instructions cannot select arbitrary destinations. | [Tool validation][profile], [network isolation][scan] |
| US-05.1 | Team | A pasted description retains the supplied link or local evidence. | [HTTP tests][http], [browser journey][browser] |
| US-05.2 | Team | A URL alone prompts for text without an external fetch. | [Paste tests][scan] |
| US-06.1 | Team | Manual and four-hour timer triggers share a single active scan. | [Scheduler][scheduler], [overlap tests][scan] |
| US-06.2 | Team | Closing the app stops scanning and mail work. | [Shutdown tests][scan], [delivery tests][mail] |
| US-06.3 | Team | Startup shows saved results and starts a single scan when due. | [Startup and interruption tests][scan] |
| US-07.1 | Team | The inclusive 72-hour boundary and fresh-first ordering hold. | [Freshness properties][fresh] |
| US-07.2 | Team | Missing, ambiguous, imprecise or future dates remain unknown. | [Freshness properties][fresh], [scan tests][scan] |
| US-07.3 | Team | A listing at 72 hours plus one second is older. Missing constraints remain unknown. | [Replay][fixture], [scan tests][scan] |

### Matches, decisions and delivery

| Criterion | Basis | Accepted behavior | Supporting record |
|---|---|---|---|
| US-08.1 | Yiyang | A supported explanation cites the confirmed claim and the received detail and identifies uncertainty. | [In-app confirmation][prior] |
| US-08.2 | Yiyang | Unsupported and injected matches are rejected or unavailable. | [Manual comparison][prior], [adversarial cases][fixture] |
| US-08.3 | Replay | The accounting listing stays visible with an empty shortlist. | [Replay][fixture] |
| US-09.1 | Yiyang | Saved and hidden decisions survive repeat scans and reopen. | [Paired review][prior], [generated sequences][saved] |
| US-09.2 | Replay | Four inputs collapse to two identities while preserving decisions. | [Replay][fixture] |
| US-09.3 | Replay | Reading details leaves status unchanged. Explicit Applied and Rejected decisions persist. | [HTTP tests][http], [replay][fixture] |
| US-10.1 | Team | The app displays results with email off by default. | [Delivery tests][mail] |
| US-10.2 | Team | Text distinguishes empty, partial, stale and failed states. | [Browser journey][browser] |
| US-11.1 | Team | Invalid recipients and disabled email prevent sending. | [Delivery tests][mail] |
| US-11.2 | Team | Opt-in binds the scan result to the configured recipient over encrypted SMTP. | [Mail doubles][mail], [TLS transport][smtp], [HTTP integration][http] |
| US-11.3 | Team | Failures preserve in-app results. Revocation and shutdown prevent further sends. | [Delivery tests][mail], [shutdown tests][scan] |
| US-12.1 | Yiyang | Original, unique confirmed bullets retain their text and provenance. | [Manual comparison][prior], [order properties][order] |
| US-12.2 | Replay | Invented, duplicate and withdrawn IDs fail validation. | [Replay][fixture] |
| US-12.3 | Yiyang | Acceptance persists the order. Rejection preserves the original profile. | [Decision review][prior], [bullet tests][bullets] |

### Controls, recovery and reproducibility

| Criterion | Basis | Accepted behavior | Supporting record |
|---|---|---|---|
| US-13.1 | Team | Claim excerpts and listing evidence are inspectable. | [Profile tests][profile], [evidence UI][job] |
| US-13.2 | Team | Explicit deletion removes active data and invalidates stale results. The UI discloses retained copies. | [Deletion tests][scan], [settings][settings], [restore tests][restore] |
| US-13.3 | Team | Critical changes retain actor, time and version references without private text. | [Audit collector][audit], [restart tests][restart] |
| US-14.1 | Team | Server checks enforce origin, session, operation and ownership restrictions. | [Access tests][access], [HTTP tests][http], [scan authorization][scan] |
| US-14.2 | Team | CSRF, cookie protections, expiry and logout guard browser writes. | [Session tests][access], [HTTP tests][http] |
| US-14.3 | Team | Protected volumes, TLS and response headers meet the selected full-app configuration. | [Startup and headers][main], [volume and TLS checks][auth] |
| US-14.4 | Team | Single-use bootstrap, failure limits, protected credentials and expiry follow the selected local design. | [Local session controls][auth], [access tests][access] |
| US-15.1 | Team | Source and model deadlines are 15 and 45 seconds. Retry guidance and lock release are respected. | [Source tests][scan], [model tests][profile] |
| US-15.2 | Team | Failed sources retain prior results and success times with partial and stale labels. | [Scan tests][scan], [browser journey][browser] |
| US-15.3 | Team | Failed validation or unavailable explanations preserve facts and safe errors. | [Scan rollback][scan], [HTTP errors][http] |
| US-16.1 | Team manual | Scheduled encrypted backups, the 24-hour loss bound and failure visibility were confirmed. | [Recovery code][recovery], [manual scope](#manual-validation-boundaries) |
| US-16.2 | Team manual | Encrypted restore, integrity, decisions and the four-hour recovery bound were confirmed. | [Restore tests][restore], [manual scope](#manual-validation-boundaries) |
| US-16.3 | Team manual | Recovery remains limited to active use, with retention and key handling confirmed under the approved design. | [Infrastructure design][design], [manual scope](#manual-validation-boundaries) |
| US-17.1 | Team manual | Protected, redacted event records and the required retention and access controls were confirmed. | [Collector][audit], [manual scope](#manual-validation-boundaries) |
| US-17.2 | Team manual | Repeated denials produced an alert and inspectable status according to the team. | [Denial handling][auth], [manual scope](#manual-validation-boundaries) |
| US-17.3 | Team | Authorized health and error views omit private details. | [Health route][routes], [settings][settings] |
| US-18.1 | Yiyang | Independent fresh-laptop replay covered the labeled synthetic cases. | [Confirmation][prior], [fixture][fixture] |
| US-18.2 | Team | Keyboard navigation, labels and readable status and error cues were confirmed. | [Browser journey][browser], [browser evidence][b6] |
| US-18.3 | Team | Cross-part review covered test evidence, rollback and dependency checks. | [Review and upgrade notes][plan], [browser rollback][b6], [CI workflow][ci] |

## Manual validation boundaries

- **Recovery.** The team confirmed scheduled backups and encrypted restore. [Dennis's earlier preflight](../../inception/plans/prototype-team-handoff.md#denniss-recovery-preflight--december-15-2026) measured a 5.6 ms restore and a 6.4 ms write gap using synthetic storage and an in-memory key. Those timings belong only to that exercise. The [backup manager][recovery] exposes a due check. [Startup][main] uses the manager for schema upgrades. The proposed 12-hour schedule is a design value. No new deployment timings, key-recovery transcript, retained-file inventory or scheduler configuration accompanied the confirmation.
- **Security monitoring.** The team confirmed protected logs and repeated-denial alerts. The collector records restricted event fields. The [Windows review broker][windows] records a 90-day retention deadline for its events. The session service limits failed bootstrap attempts. These are partial implementation references. The generic health route exposes no alert or backup-status fields. The team supplied no separate alert transcript, collector permission export or retention log.
- **Configuration.** The full application, restricted Windows review and Docker demo have different capabilities. Email and scheduling checks apply to the configured full application. Automated mail tests use doubles and TLS probes. A successful probe alone does not show inbox delivery. The local bootstrap design has no application password or administrator role. The [academic amendment][academic] limits the synthetic Windows exercise. It cannot establish full deployment recovery.
- **Review scope.** These are acceptance outcomes. No new provider requests, delivery attempts or recovery drills were made for this documentation update. Previous failed attempts, limitations and reruns remain in their original records. CI verifies the repository at the revision tested. The team confirmation supplies the manual results.

[profile]: ../../../tests/unit/test_profile.py
[confirmed]: ../../../tests/property/test_confirmed_profile.py
[fixture]: ../../../tests/integration/test_fixture_journey.py
[http]: ../../../tests/integration/test_browser_journey.py
[scan]: ../../../tests/integration/test_scan.py
[job]: ../../../src/app/static/job.js
[browser]: ../../../tests/integration/browser_journey.cjs
[scheduler]: ../../../src/app/discovery/scheduler.py
[mail]: ../../../tests/integration/test_delivery.py
[fresh]: ../../../tests/property/test_freshness.py
[saved]: ../../../tests/property/test_saved_state.py
[smtp]: ../../../src/app/delivery/smtp.py
[order]: ../../../tests/property/test_bullet_arrangement.py
[bullets]: ../../../tests/integration/test_bullet_review.py
[settings]: ../../../src/app/static/app.js
[restore]: ../../../tests/integration/test_restore.py
[audit]: ../../../src/app/foundation/audit.py
[restart]: ../../../tests/integration/test_foundation_restart.py
[access]: ../../../tests/integration/test_access.py
[main]: ../../../src/app/main.py
[auth]: ../../../src/app/foundation/access.py
[recovery]: ../../../src/app/foundation/recovery.py
[routes]: ../../../src/app/web/routes.py
[ci]: ../../../.github/workflows/test.yml
[windows]: ../../../src/app/academic_review.py
[prior]: alyssa-t1.md#acceptance-update
[design]: ../job-application-agent/infrastructure-design/infrastructure-design.md
[academic]: ../job-application-agent/infrastructure-design/academic-demo-amendment.md
[b6]: ../job-application-agent/code/b6-browser-review.md
[plan]: ../plans/job-application-agent-code-generation-plan.md
