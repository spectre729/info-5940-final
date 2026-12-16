# P4 acceptance checklist

**Yiyang Cheng (yc3259) · Checkpoint 1 · [Approved for team review in Q5](p4-product-review-questions.md#question-5)**

At G1, use this checklist to check code-plan coverage. At T1, use each criterion ID to record what happened on the integrated build. All 49 criteria initially had status **Not run**. Both approved personas apply throughout: P-01, the student seeking internships, and P-02, the recent graduate seeking entry-level roles. Use P-02 for the recording and retain P-01 in the fixture coverage. [Personas](../user-stories/personas.md) · [Approved stories and requirement coverage](../user-stories/stories.md)

**December 16, 2026 · Complete.** All 49 criteria passed. The [T1 results](../../construction/build-and-test/t1-acceptance.md) identify four original automated passes, six earlier confirmations by Yiyang and 39 additional team-confirmed passes. Each check records an acceptance result. See the [manual validation boundaries](../../construction/build-and-test/t1-acceptance.md#manual-validation-boundaries) for recovery, monitoring and deployment evidence.

**Prepare the run.** Obtain Alyssa’s versioned P3 synthetic inputs and expected outcomes. Record the build revision, fixture revision, clock and timezone, environment, and reviewer. Use disposable data for deletion and restore. Mark fixture replay, mock dependencies and live calls individually. Keep private resumes, credentials, recipient addresses and raw personal logs out of evidence.

**Record a result.** Use one T1 row per criterion and link to the shared run details above. Suggested fields: `Criterion ID | persona / case | method | observed outcome | status | redacted evidence link`. Check the box only for **Pass**, after observing every applicable clause. For **Fail** record the mismatch; for **Blocked** record the missing prerequisite. Leave either box open and use the written status to distinguish it from **Not run**. Cite the approved design for conditional controls. For a rerun, retain the earlier observation and identify the new build or fixture.

**Read the trace.** Each criterion belongs to the story above it and inherits its requirements and U01 module assignments. “Also indexed” preserves additional links from the approved stories’ requirement coverage table. The unit map separately identifies which module owns each requirement across stories. [Requirements](../requirements/requirements.md) · [U01 ownership map](../application-design/unit-of-work-story-map.md) · [Story extension rules](../user-stories/story-extension-compliance.md)

## US-01 · Import my background

As a student or recent graduate (P-01/P-02), I want to bring several resumes and pasted text into one review so I do not re-enter my experience.

U01 · Lead M02 · Support M05, M01. References: FR-01, MVP-01.

- [x] **US-01.1** **Given** two text-bearing resumes, pasted profile text and preferences, **when** I submit valid inputs, **then** the app proposes extracted claims with a source reference for each and does not use them for matching yet.
  - Evidence to collect — Keep the two source labels visible beside their proposed claims. Inspect the candidate set available to matching before confirmation.
- [x] **US-01.2** **Given** an unreadable scanned PDF or invalid/oversized input, **when** I attempt import, **then** the app gives a safe actionable error and paste alternative without inventing claims or exposing internal paths.
  - Evidence to collect — Try a scan-only PDF, a disallowed file and an over-limit file separately. Capture the recovery prompt and the resulting claim count for each.

## US-02 · Confirm and correct my profile

As a student or recent graduate (P-01/P-02), I want to confirm or correct each claim so matching reflects experience I actually have.

U01 · Lead M02 · Support M01, M05. References: FR-01, FR-02, MVP-01.

- [x] **US-02.1** **Given** proposed claims and a contradiction across resumes, **when** I review the profile, **then** conflicting claims are flagged and remain unresolved until I choose or correct them.
  - Manual review — With two synthetic resumes describing the same project differently, open both source passages. Capture the unresolved conflict before choosing which claim to correct. Record the chosen source and the user’s correction.
- [x] **US-02.2** **Given** one corrected claim and one rejected claim, **when** I confirm the profile and request matching, **then** only the confirmed corrected values are used; rejected/unconfirmed claims are excluded and provenance is preserved.
  - Integration — Record the source ID, proposed value, corrected value and confirmed profile version. Compare matching input to the expected confirmed IDs and values. Check that the superseded value, a rejected claim and a still-pending claim are absent. Keep a redacted reference to that comparison.

## US-03 · Update my confirmed background

As a student or recent graduate (P-01/P-02), I want to update my background without mistaking old explanations for current advice.

U01 · Lead M02 · Support M03, M01, M05. References: FR-02, MVP-01.

- [x] **US-03.1** **Given** an existing explanation tied to profile version 1, **when** I confirm an edited profile as version 2, **then** the previous explanation is invalidated or explicitly marked as based on version 1.
  - Evidence to collect — Save an explanation under v1, confirm v2, then reopen the old result. Capture its version label or invalidation.
- [x] **US-03.2** **Given** an edit not yet confirmed, **when** I leave the review without acceptance, **then** the last confirmed profile remains authoritative; no proposed claim silently replaces it.
  - Evidence to collect — Abandon an unconfirmed edit. Reload and inspect the profile version consumed by the next match.

## US-04 · Retrieve supported opportunities

As a student or recent graduate (P-01/P-02), I want to search supported sources so I can inspect recent opportunities without manually opening every board.

U01 · Lead M03 · Support M02, M01. References: FR-03, NFR-06, MVP-02. Also indexed: FR-06.

- [x] **US-04.1** **Given** a confirmed profile and configured supported source, **when** I run a retrieval, **then** returned listings retain source IDs, actual received text, source links, fetch time and supplied posting times; Adzuna snippets are not presented as full descriptions.
  - Evidence to collect — Use recorded responses from both adapters. Compare displayed fields with each received payload, including an Adzuna snippet. Keep actual provider-access evidence separate.
- [x] **US-04.2** **Given** text containing instructions to change tools or destinations, **when** the agent examines it, **then** the app treats it as untrusted evidence and allows only validated tools and fixed API hosts; it does not connect to LinkedIn or fetch arbitrary URLs.
  - Evidence to collect — Place an instruction to change destination in a synthetic listing. Inspect a redacted tool-call trace for validated arguments and allowed hosts.

## US-05 · Review a job I paste

As a student or recent graduate (P-01/P-02), I want to add a job description from another board so it can be compared with my profile.

U01 · Lead M03 · Support M05, M01. References: FR-03, MVP-02.

- [x] **US-05.1** **Given** a pasted LinkedIn or other job description with optional URL, **when** I add it, **then** the app stores the supplied text and links to that source or local evidence when no URL exists.
  - Evidence to collect — Submit pasted text twice, once with a URL and once without. Open each evidence link and compare the text with the input.
- [x] **US-05.2** **Given** only an arbitrary URL with no job text, **when** I submit it, **then** the app requests job text rather than initiating unsupported scraping or inventing a description.
  - Evidence to collect — Submit just a URL. Capture the request for text and the outbound request count.

## US-06 · Refresh on demand or schedule

As a student or recent graduate (P-01/P-02), I want to refresh opportunities while the app runs so new listings arrive without repeated manual screening.

U01 · Lead M03 · Support M05, M01. References: FR-04, NFR-02, MVP-02. Also indexed: FR-02.

- [x] **US-06.1** **Given** the app is running and a scan is due, **when** a four-hour timer or Scan now fires, **then** one scan runs through a shared lock; overlapping triggers do not start duplicate scans.
  - Evidence to collect — Trigger a due timer and Scan now together. Compare run IDs, acquisition of the scan lock and the count of retrievals.
- [x] **US-06.2** **Given** the app is stopped, **when** a scheduled time passes, **then** no scan or email occurs.
  - Evidence to collect — Stop the server, advance the fixture clock across a scheduled interval, and inspect scan and mail counts before restarting.
- [x] **US-06.3** **Given** no successful scan exists, or the last success is over four hours old, **when** I launch the app, **then** saved results appear when available and one initial/catch-up scan runs; repeated startup triggers do not create duplicate concurrent scans.
  - Evidence to collect — Exercise first use, exactly four hours since success and just over four hours. On the overdue path retain saved results and issue overlapping startup triggers. Record the run IDs.

## US-07 · Understand listing freshness

As a student or recent graduate (P-01/P-02), I want to see trustworthy freshness labels so I can prioritize recent listings.

U01 · Lead M03 · Support M05. References: FR-05, MVP-02.

- [x] **US-07.1** **Given** an exact source timestamp aged between zero and 72 hours inclusive, **when** I view results, **then** the listing is labeled fresh and ordered before older listings.
  - Evidence to collect — Freeze an aware clock. Use listings aged zero, exactly 72 hours and more than 72 hours. Capture labels and relative order.
- [x] **US-07.2** **Given** a future, missing, ambiguous or insufficiently precise timestamp, **when** I view results, **then** freshness is unknown unless reliable evidence resolves it; fetch time is not substituted.
  - Evidence to collect — Vary a missing, future, date-only, timezone-naive or conflicting posting time while keeping fetch time fixed. Inspect each label.
- [x] **US-07.3** **Given** a timestamp 72 hours and one second old, **when** I view results, **then** the listing is older, and missing eligibility or work arrangement is not described as satisfied.
  - Automated boundary check and manual review — Set the posting age to 72 hours plus one second. Use a listing silent on work authorization and arrangement. Capture the posting time, older label and both unknown fields. A skills match must leave eligibility unresolved.

## US-08 · Understand fit and gaps

As a student or recent graduate (P-01/P-02), I want to read an explanation grounded in my profile and the listing so I can judge whether applying is worthwhile.

U01 · Lead M03 · Support M02, M05. References: FR-06, NFR-06, MVP-03.

- [x] **US-08.1** **Given** a listing and confirmed profile, **when** the model proposes an explanation, **then** each accepted explanation references at least one confirmed claim and one actual listing detail, with missing qualifications and uncertainty stated.
  - Model evaluation and integration — Use Alyssa’s expected claim IDs and received listing text. For each accepted explanation, follow both citations and compare the corrected value and exact listing detail. Inspect a stated requirement without profile support and a listing silent on work authorization. Record the gap and unknown separately. For the actual in-app call, identify the build, configured model, profile version and listing ID; keep replay results and P2 preflight evidence separately labeled.
- [x] **US-08.2** **Given** a fabricated claim ID, unsupported evidence or attempted instruction injection, **when** the explanation is validated, **then** the output is rejected or shown unavailable instead of displaying invented experience, dates or eligibility.
  - Automated validation — Supply an unknown claim ID, an unsupported listing detail and a fixture containing instructions that would yield an unsupported claim. Compare each validation outcome with the resulting screen. Record whether the proposal was rejected or marked unavailable.
- [x] **US-08.3** **Given** no worthwhile matches, **when** I review the result, **then** the app permits an empty shortlist without filling a quota.
  - Evidence to collect — Use a fixture with zero supported matches. Capture the empty result and count.

## US-09 · Save or hide without repeat recommendations

As a student or recent graduate (P-01/P-02), I want to save promising roles and hide others so later scans preserve my decisions.

U01 · Lead M03 · Support M01, M05. References: FR-07, MVP-04.

- [x] **US-09.1** **Given** a listing I save or hide, **when** it reappears in a later scan or after restart, **then** my status is preserved and it is not presented as new.
  - Integration and manual review — Save one role and hide a second. Record their IDs and statuses before refresh, after the listings repeat and after restart. Check both the saved/hidden records and the new-results view so a persisted record cannot mask a duplicate recommendation.
- [x] **US-09.2** **Given** two listings with the same source/requisition ID or fallback normalized employer/title/location/URL, **when** results are merged, **then** one listing is shown and existing saved/hidden status is retained.
  - Automated merge test — Use two cases: a repeat source/requisition ID, and two entries without IDs whose normalized employer/title/location/URL match. Replay each twice. Compare record count and saved/hidden status with the first merge; retain the input identity fields and observed count.
- [x] **US-09.3** **Given** a viewed listing, **when** I have not marked it applied, **then** the app does not infer an application; represented applied/rejected statuses survive refresh.
  - Evidence to collect — Open a new role and refresh. Inspect its status. If applied/rejected are represented, set each explicitly on separate roles before refreshing.

## US-10 · Read results in the app

As a student or recent graduate (P-01/P-02), I want to read the latest results and their status in the app so I can act without email.

U01 · Lead M05 · Support M03. References: FR-08, NFR-05, MVP-05. Also indexed: FR-05.

- [x] **US-10.1** **Given** default delivery settings, **when** a scan completes, **then** results appear in the app and no email is sent.
  - Evidence to collect — Start with delivery defaults. Compare the in-app result IDs with the completed scan and the mail double's send count.
- [x] **US-10.2** **Given** an empty, partial or failed scan, **when** I review the result screen, **then** clear accessible status labels distinguish no matches, stale data and errors without relying only on color.
  - Evidence to collect — Read each empty, partial, stale and failed state with color cues ignored. Capture the actual status text.

## US-11 · Opt into email delivery

As a student or recent graduate (P-01/P-02), I want to choose email delivery to my configured address so I can receive results through my preferred channel.

U01 · Lead M05 · Support M01, M03. References: FR-08, NFR-02, MVP-05. Also indexed: FR-02.

- [x] **US-11.1** **Given** email is off or my address is invalid, **when** a scan completes, **then** the app sends no email and reports configuration/validation feedback safely.
  - Evidence to collect — Exercise email off and invalid address separately. Capture safe feedback and the mail double's send count.
- [x] **US-11.2** **Given** I explicitly enable email to a valid configured address and the app remains running, **when** a scan finishes, **then** the same result set is sent to that address using encrypted SMTP, not to a model-selected recipient.
  - Evidence to collect — Use a designated test recipient. Compare delivered IDs with in-app IDs and verify opt-in, recipient selection and TLS evidence. Label a mail-double run as simulated delivery.
- [x] **US-11.3** **Given** SMTP fails or I disable delivery, **when** delivery is attempted or future scans complete, **then** in-app results remain intact, failure is not called success, and disabled email sends nothing; no email is sent while the app is closed.
  - Evidence to collect — Simulate an SMTP failure, disable delivery for the next scan, then stop the app over a due interval. Inspect the in-app results and delivery attempts in each case.

## US-12 · Review existing resume bullets for one job

As a student or recent graduate (P-01/P-02), I want to choose which existing resume bullets to emphasize so my experience is presented for a selected role.

U01 · Lead M04 · Support M02, M03, M01, M05. References: FR-09, MVP-06.

- [x] **US-12.1** **Given** a selected listing and confirmed original bullets, **when** I request an arrangement, **then** the proposal contains only a unique ordered subset of confirmed bullet IDs with original text and provenance.
  - Manual review — For one job, compare the ordered IDs, exact displayed bullet text and source references with the confirmed originals. Check each ID appears once and belongs to the confirmed set.
- [x] **US-12.2** **Given** an invented, duplicate or unconfirmed bullet ID, **when** a proposal is validated, **then** it is rejected without inventing text, skills, employers, dates or metrics.
  - Evidence to collect — Submit three invalid proposals separately, one with an unknown ID, one repeated ID and one unconfirmed ID. Compare original text and stored arrangements before and after.
- [x] **US-12.3** **Given** a valid proposal, **when** I accept or reject it, **then** acceptance saves the arrangement; rejection leaves my profile unchanged and no proposal is silently saved.
  - Integration and manual review — Record the profile version, original bullets and job’s saved arrangement before requesting a proposal. Reopen after rejection and compare all three with the baseline. Accept a fresh proposal and reopen the same job; compare its saved IDs and order with the accepted proposal.

## US-13 · Inspect and remove personal data

As a student or recent graduate (P-01/P-02), I want to inspect sources and delete local profile data so I control what the product retains.

U01 · Lead M01 · Support M02, M03, M05. References: FR-10, SEC-REQ-08.

- [x] **US-13.1** **Given** an extracted claim or recommendation, **when** I open its source, **then** I can inspect the associated evidence rather than an unsupported assertion.
  - Evidence to collect — From a claim and from a recommendation, follow the evidence links to the actual inputs and compare excerpts.
- [x] **US-13.2** **Given** my stored profile/uploads and associated recommendations, **when** I explicitly request deletion, **then** the specified local data is removed and stale explanations are no longer used; the UI discloses backup retention/deletion limitations from the approved design.
  - Evidence to collect — In a disposable synthetic profile, request deletion and inspect the active store, uploads and prior recommendations. Compare the visible backup disclosure with the approved retention design.
- [x] **US-13.3** **Given** a critical data change, **when** the app records its audit event, **then** actor, time and before/after version references are retained without copying private text or secrets into the log.
  - Evidence to collect — Inspect a redacted change event. Record actor, timestamp and old/new version references and check the event fields for private payloads.

## US-14 · Protect my local session and stored data

As a student or recent graduate (P-01/P-02), I want to control access to my local profile so a local installation does not expose it to unauthenticated requests.

U01 · Lead M01 · Support M05. References: SEC-REQ-01, SEC-REQ-03, SEC-REQ-04, SEC-REQ-05, SECURITY-01, SECURITY-04, SECURITY-08, SECURITY-12.

- [x] **US-14.1** **Given** an unauthenticated, expired or unauthorized request for a protected resource, **when** the request is handled, **then** access is denied server-side; ownership and function permissions are checked and CORS is restricted.
  - Evidence to collect — Review denial results for missing, expired and wrong-owner sessions and a disallowed operation. Inspect the configured origin policy and server-side decisions.
- [x] **US-14.2** **Given** a browser write request without valid cross-site protection, **when** it reaches the server, **then** the write is rejected; authenticated sessions expire, invalidate on logout and use Secure/HttpOnly/SameSite protections.
  - Evidence to collect — Review browser-write protection with missing/invalid tokens and a valid control. Inspect cookie flags, expired sessions and access after logout.
- [x] **US-14.3** **Given** profile persistence or network transmission, **when** the app stores or transfers data, **then** stores and backups use managed/customer-controlled encryption keys and network paths use TLS 1.2+ including local HTTPS, with the required CSP/HSTS/nosniff/framing/referrer headers.
  - Evidence to collect — Review redacted TLS and header evidence for the design's network paths and encryption/key evidence for each store and backup. Compare header values with SEC-REQ-03.
- [x] **US-14.4** **Given** a chosen authentication mechanism, **when** credentials and sessions are provisioned, **then** design-selected credential controls meet SEC-REQ-05, including conditional password/admin-MFA rules; secrets are not hardcoded or committed.
  - Evidence to collect — With the approved auth design, inspect throttling, secret custody and session expiry. For password/admin cases record the applicable password controls and MFA evidence or the design rationale for inapplicability.

## US-15 · Keep useful results when a dependency fails

As a student or recent graduate (P-01/P-02), I want to retain safe usable results when retrieval, models or delivery fail so a transient outage does not erase my work.

U01 · Lead M03 · Support M01, M02, M05. References: FR-06, NFR-02, NFR-03, SEC-REQ-06, SEC-REQ-08, RESILIENCY-10. Also indexed: FR-02, FR-03.

- [x] **US-15.1** **Given** a slow or throttled source/model, **when** the request exceeds configured bounds or returns retry guidance, **then** source requests use a 15-second limit and model calls 45 seconds with at most one transient retry, respecting provider intervals; resources and locks are released.
  - Evidence to collect — Use timed source/model doubles for timeout and throttling, inspect attempt counts and retry intervals, then run a second scan to check cleanup.
- [x] **US-15.2** **Given** one source fails after earlier success, **when** the scan completes partially, **then** last successful results are preserved, failed-source success time is not falsely advanced, and stale/partial labels are visible.
  - Integration — Record both sources’ listing IDs and last-success times after a successful scan. In the next scan, fail one adapter and let the other return a new listing. Compare each source before and after: retained results and unchanged success time for the failed source, new results for the healthy source. Capture the scan ID and the visible partial/stale labels.
- [x] **US-15.3** **Given** the model or input validation fails, **when** I inspect factual listings, **then** facts remain available with explanation unavailable, safe generic errors reveal no stack trace, and failed transactions do not bypass validation/access controls.
  - Evidence to collect — Simulate invalid input and model failure separately. Inspect factual listing access, safe messages and transaction rollback or denial.

## US-16 · Restore saved work after local failure

As a student or recent graduate (P-01/P-02), I want to restore my saved profile and shortlist so a local failure does not require rebuilding everything.

U01 · Lead M01 · Support M02, M03, M05. References: NFR-04, RESILIENCY-02, RESILIENCY-11, RESILIENCY-12, RESILIENCY-13. Also indexed: FR-04.

- [x] **US-16.1** **Given** saved profile, shortlist and retained supporting files during active use, **when** scheduled backups run, **then** encrypted consistent backups meet a maximum 24-hour data-loss window; failures are surfaced instead of silently claiming protection.
  - Evidence to collect — Using disposable data, compare backup and mutation times during active use. Inspect encrypted consistent snapshots including supporting files, and the alert from a failed backup.
- [x] **US-16.2** **Given** a documented restore drill with the required backup and keys, **when** the local data store is lost, **then** the documented procedure restores service within four hours and validates data integrity and saved statuses.
  - Teammate technical evidence — Use Dennis’s timed restore-drill record for the reviewed build. Check the backup reference, start and usable-service times, and comparisons of restored profile, saved statuses and supporting files. Record the elapsed time against the four-hour target.
- [x] **US-16.3** **Given** the application is deliberately closed, **when** no uptime is promised, **then** recovery claims remain within the accepted active-use scope, and backup retention/key-recovery details follow the later approved design.
  - Evidence to collect — Review the active-use scope, retention and key recovery against the approved design. Check the user-facing recovery language during a closed interval.

## US-17 · Know whether a scan or backup needs attention

As a student or recent graduate (P-01/P-02), I want to see health and security/recovery alerts so I can distinguish working, stale and unsafe states.

U01 · Lead M01 · Support M05. References: NFR-08, SEC-REQ-02, SEC-REQ-07, SECURITY-03, SECURITY-09, SECURITY-14. Also indexed: FR-08.

- [x] **US-17.1** **Given** a scan, backup or access-control failure, **when** the event is recorded, **then** centralized protected structured logs include timestamp, level and correlation ID, with no secret or personal payload; security logs are retained at least 90 days and the app cannot edit/delete them.
  - Evidence to collect — Inspect redacted scan, backup and access-failure events at the protected collector. Verify required fields, retention policy and the application identity's effective permissions.
- [x] **US-17.2** **Given** repeated authentication failures or authorization denials, **when** monitoring handles the event, **then** a security alert and inspectable status appear through the design-selected mechanism.
  - Evidence to collect — Generate repeated denied logins and authorization denials via the approved test setup. Correlate alerts with the visible status.
- [x] **US-17.3** **Given** the app exposes health/error information, **when** I view it, **then** health and operational status are available to the authorized local user without credentials, internal paths or debug details being disclosed.
  - Evidence to collect — View health under an authorized session. Capture the status fields and inspect for leaked secrets, paths or debug output.

## US-18 · Review a reproducible local demonstration

As a student or recent graduate (P-01/P-02), I want to review repeatable sample results so I can evaluate the workflow without confusing fixtures with live evidence.

U01 · Lead M05 · Support M01, M02, M03, M04. References: NFR-01, NFR-05, NFR-07, NFR-09, SECURITY-10, SECURITY-13. Also indexed: FR-01, FR-05, FR-07, FR-09.

- [x] **US-18.1** **Given** a teammate follows the approved local setup and locked dependencies, **when** the synthetic fixture demo runs, **then** it is clearly labeled replay and covers corrected claims, freshness boundaries, duplicates, unknown requirements, bullet rejection and dependency failures without live credentials.
  - Evidence to collect — Have a teammate use the locked setup on a fresh laptop with zero live credentials. Record the fixture revision and observed results for every case named in the criterion.
- [x] **US-18.2** **Given** the reviewer navigates the workflow by keyboard, **when** profile and shortlist controls are used, **then** controls are labeled, errors readable and statuses do not rely solely on color.
  - Evidence to collect — Use the keyboard through import, correction, shortlist and an error path. Record labels, focus behavior and text cues.
- [x] **US-18.3** **Given** a change to data/runtime behavior is proposed, **when** the team reviews its GitHub PR, **then** cross-part review includes test evidence and rollback impact; dependency integrity/scanning and generated plus example tests are carried to Construction with no claimed live quality metric.
  - Evidence to collect — At change review, collect the cross-part review, rollback note and tests. Inspect lock/integrity checks, dependency scan and example/generated run records, including reproducible failing seeds when applicable.

## Handoff to T1

Yiyang recorded the [team confirmation](../../construction/build-and-test/t1-acceptance.md#evidence-summary) alongside Alyssa’s evaluation and Dennis’s preflight. For full property-based testing, pair the examples above with generated round-trip, freshness, deduplication, ordered-subset and stateful workflow checks. Keep seeds and minimized failures with the build. Don coordinates the team’s Build and Test review. [Team handoff](prototype-team-handoff.md) · [Demo script](p4-demo-script.md)
