# AI Job Application Agent prototype handoff

**Final submission: Wednesday, December 16, 2026, at 11:59 p.m.** Inception is approved. Construction starts with Functional Design for `job-application-agent` (U01), one local FastAPI application. Don, Dennis, Alyssa, and Yiyang can begin their four kickoff tasks in parallel.

The prototype lets students and recent graduates confirm claims from multiple resumes and pasted profile text, scan supported sources for jobs, and review a shortlist backed by listing and profile evidence. It prioritizes verified postings from the last 72 hours, preserves saved decisions across scans, delivers results in-app with optional email, and lets the user review an arrangement of existing confirmed resume bullets for a selected job.

## Start in parallel

| Task | Lead | Status | Handoff |
| --- | --- | --- | --- |
| P1. Resume AI-DLC | Don Seo (ds2549) | Ready | Verify AI-DLC v1.0.1, check any milestone feedback, and open the shared U01 Functional Design session. Bring feedback that affects approved scope into the workflow. |
| P2. Check provider access and local setup | Dennis Chen (dc777) | Ready | Report model, Adzuna US, USAJOBS, and SMTP access checks using synthetic inputs. Bring local authentication, encryption, logging, and recovery options to design review. Flag any model change for team approval. |
| P3. Prepare fixtures and evaluation | Alyssa Cohen (ac2726) | Ready | Share synthetic resumes, listings, and expected results with Dennis and Yiyang. Include a corrected claim, a repeat listing, fresh and unknown timestamps, ambiguous eligibility, and a provider failure. |
| P4. Prepare acceptance and demo | Yiyang Cheng (yc3259) | Ready | Share a story-based acceptance checklist before code-plan approval. Draft the demo from profile correction through an evidence-backed shortlist and bullet review. Use Alyssa’s fixtures when available. |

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
