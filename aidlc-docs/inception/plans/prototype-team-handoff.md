# AI Job Application Agent prototype handoff

**Final submission: Wednesday, December 16, 2026, at 11:59 p.m.** Inception is approved. Construction starts with Functional Design for `job-application-agent` (U01), one local FastAPI application. Don, Dennis, Alyssa, and Yiyang can begin their four kickoff tasks in parallel.

The prototype lets students and recent graduates confirm claims from multiple resumes and pasted profile text, scan supported sources for jobs, and review a shortlist backed by listing and profile evidence. It prioritizes verified postings from the last 72 hours, preserves saved decisions across scans, delivers results in-app with optional email, and lets the user review an arrangement of existing confirmed resume bullets for a selected job.

## Start in parallel

| Task | Lead | Status | Handoff |
| --- | --- | --- | --- |
| P1. Resume AI-DLC | Don Seo (ds2549) | Ready | Verify AI-DLC v1.0.1, check any milestone feedback, and open the shared U01 Functional Design session. Bring feedback that affects approved scope into the workflow. |
| P2. Check provider access and local setup | Dennis Chen (dc777) | In progress — optional SMTP verification pending | Local toolchain, both live job sources, and Gemini structured extraction verified. See the [P2 results and setup options](#p2-preflight-results). |
| P3. Prepare fixtures and evaluation | Alyssa Cohen (ac2726) | Ready | Share synthetic resumes, listings, and expected results with Dennis and Yiyang. Include a corrected claim, a repeat listing, fresh and unknown timestamps, ambiguous eligibility, and a provider failure. |
| P4. Prepare acceptance and demo | Yiyang Cheng (yc3259) | Done locally — four P4 documents approved by Yiyang and validated; ready for Don’s cross-part review | Review the [acceptance checklist](p4-acceptance-checklist.md) before code-plan approval. See the [demo script](p4-demo-script.md), [presentation outline](p4-presentation-outline.md) and [consistency review](p4-consistency-review.md). Use Alyssa’s fixtures when available. |

## Build order and handoffs

Update the status as work moves. **Ready** means the prerequisites are met. **Waiting on** names the prerequisite that still needs to land. Use **In progress** while work is underway and **Done** once the receiving teammate can use the handoff. Review the table at each working session.

| Task | Lead and reviewers | Status | Handoff that unlocks the next step |
| --- | --- | --- | --- |
| G1. Approve the U01 code plan | Don leads. All four approve. | Waiting on U01 design gates | Complete Functional Design, NFR Requirements, NFR Design, and local Infrastructure Design, then approve the code plan. Use P2 access results and P4 acceptance criteria in the relevant reviews. |
| B1. Shared contracts and local foundation | Dennis leads. Don tracks approvals and evidence. | Waiting on G1 | Deliver shared IDs, profile versions, evidence and error interfaces, authenticated HTTPS, encrypted storage and backups, and protected audit boundaries. Verify safeguards with synthetic data before using personal data. |
| B2. Confirmed profile and model gateway | Alyssa leads. Dennis reviews gateway and storage interfaces. | Waiting on B1 | Deliver persisted, versioned profiles with claim provenance and validated model output. Only confirmed claims reach matching. While B2 runs, Dennis can prepare adapter fixtures and delivery test cases. |
| B3. Delivery interface | Dennis leads. | Waiting on B2 | Deliver persisted in-app results, the recipient and consent interface, and an SMTP test double. This gives discovery a delivery interface before the web screens are connected. |
| B4. Discovery and shortlist | Dennis leads adapters, scheduling, freshness, deduplication, and saved status. Alyssa leads fit explanations and evidence review. | Waiting on B3 | Deliver selectable listings and recommendations that cite confirmed claims and listing evidence. Keep pasted inputs and labeled fixtures usable when live sources fail. Preserve saved status and distinguish partial or stale results. |
| B5. Reviewed bullet arrangement | Alyssa leads. Yiyang reviews story acceptance. | Waiting on B4 | Connect a selected job to an ordered set of existing confirmed bullet IDs and render the original text. Verify that rejecting a proposal leaves the profile unchanged. |
| B6. Web integration | Alyssa leads review screens. Dennis connects backend and delivery. Yiyang reviews the journey. | Waiting on B5 and prior feature handoffs | Assemble the authenticated journey, including loading, empty, and error states. Review screens and acceptance cases can be prepared against approved interfaces before the backend is complete. |
| T1. Build and Test | Don coordinates. Dennis leads integration and recovery checks. Alyssa leads evaluation. Yiyang checks story acceptance. | Waiting on integrated U01 and code approval | Record actual results for the integrated prototype, including known failures. Don leads the team’s Build and Test approval. |
| S1. Final documentation, recording, and submission | Yiyang leads the README and recording. Dennis supplies setup commands. Alyssa supplies evaluation results. Don coordinates submission. | Waiting on T1 for final verification | Draft the README and recording outline in parallel with the build. Finalize them against the tested app, verify both links, and submit them on Canvas. Each teammate completes their own peer evaluation. |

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
| SMTP | Blocked | No relay configuration was available to the shell. Dennis will verify the relay certificate, TLS, and authentication after configuration. Check delivery separately with an approved test inbox. |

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
- [ ] Verify SMTP TLS and authentication when relay configuration is available.

## Final checks

- [ ] Run the fixture journey with synthetic inputs and show the actual LLM extracting or interpreting evidence. Check profile correction, sourced explanations, save and refresh, duplicate suppression, and bullet accept and reject. Record live provider checks separately from fixture replay.
- [ ] Test the 72-hour boundary, four-hour scanning and startup catch-up, restart and provider failures, email opt-in, and no scanning or sending while closed. Record example and property-based tests, access checks, and encrypted restore evidence against the four-hour recovery and 24-hour data-loss targets.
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
