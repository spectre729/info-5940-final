# AI-DLC State Tracking

## Project Information
- Project: INFO 5940 final project; product name AI Job Application Agent.
- Project type: Greenfield.
- Start date: 2026-11-19T17:18:08Z
- Current stage: U01 Code Generation, Step 8. B6 and [PR #24](https://github.com/spectre729/info-5940-final/pull/24) merged. P3 merged in [PR #15](https://github.com/spectre729/info-5940-final/pull/15) after Ubuntu checks passed. All 49 T1 acceptance criteria have recorded passes. Team code review and formal Build and Test approval remain open.
- Installed version: v1.0.1 verified against the tagged core and rule details; see the functional design plan.

## Workspace State
- Existing application code: B1 through B6 and the Step 8 replay fixtures are on `main`.
- Proposed build system/language: Python 3.12 with uv; FastAPI local application per completed technical environment, input baseline accepted in Question 10.
- Reverse Engineering needed: No.
- Workspace root: /Users/dchen/Code/info-5940-final

## Code Location Rules
- Application code belongs at workspace root, never aidlc-docs/.
- Documentation belongs in aidlc-docs/; existing root README is the assignment overview.

## Stage Progress
- [x] Workspace Detection.
- [x] Reverse Engineering assessment: skipped, no application code.
- [x] Requirements Analysis: requirements and extension matrix reviewed with no changes requested; approval recorded in audit.md.
- [x] User Stories: 2 personas, 18 stories and extension matrix approved in chat.
- [x] Workflow Planning: execution plan and extension matrix approved in chat.
- [x] Application Design: five required documents and extension matrix approved in chat.
- [x] Units Generation: U01/five modules and dependency/story/extension maps approved in chat.
- [x] Milestone document review: completed; stopped before Construction. Release provenance/commit/push/accessibility/Canvas checks remain external handoff items.
- [x] U01 Functional Design reviewed and closed.
- [x] G1 and Code Generation planning. Dennis confirmed the shared plan was approved.
- [ ] U01 Code Generation in progress.
- [ ] Operations: not required by assignment.

## Extension Configuration

| Extension | Enabled | Decided At |
|---|---|---|
| Security Baseline | Yes | Requirements Analysis, Question 7 |
| Resiliency Baseline | Yes | Requirements Analysis, Question 8 |
| Property-Based Testing | Yes - full | Requirements Analysis, Question 9 |

All full rule files loaded. Follow-ups 1-3 confirmed A; recovery correction explicitly supplied in chat. Requirements-level coverage recorded in requirements-extension-compliance.md. No runtime compliance claimed. All Inception stage approvals recorded; future Construction retains its separate design/code/test gates.

## Next Step
- [x] Alyssa Cohen (ac2726) recorded four replay passes. [Yiyang Cheng (yc3259)](https://github.com/spectre729/info-5940-final/pull/24#pullrequestreview-6365527544) confirmed six more on December 16. [Acceptance update](construction/build-and-test/alyssa-t1.md#acceptance-update) covers all ten criteria in PR #24.
- [x] Yiyang Cheng (yc3259) recorded the team confirmation for 39 further criteria. The [T1 report](construction/build-and-test/t1-acceptance.md) maps all 49 results to the evidence. Backup scheduling, encrypted restore, protected logs and denial alerts were manually confirmed.
- [ ] Complete remaining Step 8 documentation and team review. Don coordinates formal code and Build and Test approvals.

B4 is Done. [PR #18](https://github.com/spectre729/info-5940-final/pull/18) merged as `9c88eda` after Alyssa’s cross-part review, as confirmed by Yiyang. The [B4 handoff](construction/plans/job-application-agent-code-generation-plan.md#b4-service-handoff) records CI and resolution of all ten review threads.

B5 is Done. [PR #17](https://github.com/spectre729/info-5940-final/pull/17) merged as `12bfd00` after [independent cross-part approval](construction/plans/b5-cross-part-review-questions.md#question-1) and 179 passing Linux tests. Yiyang Cheng (yc3259) integrated Don Seo’s service with B4 and verified [US-12 at the service boundary](construction/plans/job-application-agent-code-generation-plan.md#us-12-service-verification).

Yiyang Cheng (yc3259) leads B6 frontend integration against the [HTTP contract](construction/plans/job-application-agent-code-generation-plan.md#b6-backend-and-delivery-handoff) implemented by Dennis Chen at `f3241ee`. The [Windows browser review](construction/job-application-agent/code/b6-browser-review.md) records the completed implementation, synthetic checks and limitations. Yiyang selected Option B with Copy link during local review. The [B6 posting revision](construction/plans/job-application-agent-code-generation-plan.md#b6-posting-revision) has [local implementation approval](construction/plans/b6-posting-design-questions.md#question-1). The [revised preview and checks](construction/job-application-agent/code/b6-browser-review.md#posting-revision-evidence) are ready for Yiyang’s review. No Git submission is authorized. Independent cross-part review, full Unix verification, U01 code approval and T1 acceptance remain open.

**Prior handoffs.** See the [B3 delivery handoff](construction/plans/job-application-agent-code-generation-plan.md#b3-implementation-evidence-and-b4-handoff). Don coordinates the remaining U01 work. P4 preparation merged in [PR #10](https://github.com/spectre729/info-5940-final/pull/10). All 49 criteria await T1. B2 merged in [PR #13](https://github.com/spectre729/info-5940-final/pull/13) with [review fixes and CI evidence](construction/plans/job-application-agent-code-generation-plan.md#b2-follow-up-on-pr-13). The [fixture decision](construction/plans/b1-handoff-questions.md) accepts the [second-laptop evidence](construction/plans/job-application-agent-code-generation-plan.md#b1-implementation-evidence) for this interface only. Verify operating-system safeguards during local integration.

## Input Document Templates
- inputs/vision.md: whole-team review recorded on 2026-11-24. Approval reference in audit.md: Requirements Analysis - vision team review recorded, 2026-11-24T21:18:06Z. Confirmed name AI Job Application Agent, OpenAI gpt-6.1-terra, Adzuna, USAJOBS, pasted LinkedIn jobs, four-hour refresh, and user-reviewed bullet arrangement. README was not edited.
- inputs/technical-environment.md: populated proposal read on resumption; accepted as input baseline in Question 10. Embedded Python examples parse; pure freshness test passes. No application build or live access tested.

## Execution Plan Summary
- Inception: 6 executing/completed stages (Workspace Detection, Requirements Analysis, User Stories, Workflow Planning, Application Design, Units Generation); Reverse Engineering skipped.
- Future Construction: Functional Design, NFR Requirements, NFR Design, local Infrastructure Design as applicable, per-unit Code Generation, then Build and Test; separate authorization required.
- Operations: skipped placeholder.

## B6 local review update

December 14, 2026 · U01 Code Generation remains at Step 7. Yiyang selected an isolated Windows live review and authorized protected local credential preparation. The [proposed amendment](construction/plans/job-application-agent-code-generation-plan.md#b6-windows-live-review) awaits [explicit approval](construction/plans/b6-windows-live-review-questions.md#question-1) before coding. Live testing is reserved for Yiyang. No provider requests made or usage counter initialized. Existing synthetic preview and all shared review gates remain unchanged.

## B6 Windows review and reproducibility request

December 14, 2026 · U01 Code Generation remains at Step 7. Yiyang approved 7.L1–7.L7. The [local review evidence](construction/job-application-agent/code/b6-browser-review.md#manual-windows-review-evidence) supersedes the earlier pending design decision. Offline checks passed within the documented Windows scope. The authenticated review is locked pending owner, platform, protected service and provider verification. No live attempts were made or granted to other installations. Steps 7.L1 and 7.L7 remain open.

The [proposed portability changes](construction/plans/job-application-agent-code-generation-plan.md#b6-teammate-reproducibility) await [Yiyang's decision](construction/plans/b6-portable-review-questions.md#question-1). README implementation, cross-platform enrollment and future allocation changes are paused. All formal team checkpoints remain open as previously recorded.

## Windows readiness follow-up

December 14, 2026 · [Activation evidence](construction/job-application-agent/code/b6-browser-review.md#december-14-windows-activation-check) supersedes the earlier owner and funding blockers. Dennis's confirmation was recorded as relayed by Yiyang. The authenticated readiness window is locked. No provider calls, active grant, ledger initialization or budget reset. Registration and data-use evidence, trusted TLS, independent protected storage, recovery and receiver verification remain open. U01 Step 7, the pending portability decision and all team gates are unchanged.

## Adzuna-only academic review

December 14, 2026 · U01 Code Generation, Step 7. [Adzuna-only offline review](construction/job-application-agent/code/b6-browser-review.md#adzuna-only-offline-review) replaces the previous review limits with one Adzuna, zero USAJOBS and two Gemini attempts. No real calls. The [isolated deployment decision](construction/plans/b6-academic-demo-questions.md#question-1) is pending before implementation of 7.A1–7.A4 or an enabled live launch. The separate portability proposal, formal team reviews, Git submission and T1 remain pending.

## Academic launcher active on Windows

December 14, 2026 · U01 Code Generation remains at Step 7. [Yiyang's approval](construction/plans/b6-academic-demo-questions.md#question-1) covers the isolated academic Windows launcher. [Verification and activation](construction/job-application-agent/code/b6-browser-review.md#academic-launch-verification) supersede the read-only readiness status for this demonstration. The single protected grant was provisioned after offline checks. Authentication and the enabled search control were verified with zero requests dispatched at launch. 7.A1–7.A3 are complete. 7.A4 and 7.L7 await the student's manual search and subsequent evidence. No approval of full recovery, portability, T1, Git submission or formal stage progression.

## First manual search observed

December 14, 2026 · U01 Code Generation remains at Step 7. [7.A4 and 7.L7 evidence](construction/job-application-agent/code/b6-browser-review.md#first-manual-adzuna-run) records Yiyang's single manual search and receipt reconciliation. One Adzuna request succeeded, three rows were skipped and the scan failed. No Gemini or USAJOBS attempts. The grant is closed with both unused Gemini attempts locked. Live matching, links and Applied remain unverified. [7.V1–7.V3](construction/plans/b6-adzuna-validation-questions.md#question-1) await approval for offline work only. No new authorization or formal progression.

## Adzuna correction in progress

December 14, 2026 · Yiyang approved [7.V1–7.V3 and a separate manual extension](construction/plans/job-application-agent-code-generation-plan.md#second-manual-search-authorization). The first grant stays closed until offline checks pass. U01 Code Generation remains at Step 7.

## Second manual review ready

December 14, 2026 · U01 Code Generation remains at Step 7. [7.V1–7.V4](construction/plans/job-application-agent-code-generation-plan.md#adzuna-validation-correction) complete for local corrections, offline verification and [second launch](construction/job-application-agent/code/b6-browser-review.md#second-manual-launch). Protected extension recorded once. Cumulative usage at launch was one of two Adzuna, zero of two Gemini and zero USAJOBS. Await Yiyang's manual action. No automatic retry, new grant, T1, formal stage progression or Git submission.

## Original Adzuna links implemented locally

December 14, 2026 · U01 Code Generation remains at Step 7. [7.U1–7.U3](construction/plans/job-application-agent-code-generation-plan.md#original-adzuna-destinations) complete. [Second run and offline evidence](construction/job-application-agent/code/b6-browser-review.md#original-adzuna-destinations) supersede the pending search status. The previous run kept three cards without URLs and both model attempts failed. All four authorized attempts are spent. The revised authenticated Chrome window uses the same closed ledger. No additional requests or Git submission.

## Discover redesign in progress

December 14, 2026 · Yiyang approved [the Discover redesign and B6 submission](construction/plans/job-application-agent-code-generation-plan.md#discover-redesign). U01 Code Generation remains at Step 7. No additional provider test or manual preview gate. The existing personal allowance remains exhausted.

## B6 ready for cross-part review

December 14, 2026 · [Discover implementation and offline evidence](construction/job-application-agent/code/b6-browser-review.md#discover-redesign-and-team-handoff) supersede the prior manual preview gate. Yiyang authorized direct PR submission. Dennis's backend is retained. No provider test, grant change or independent approval. B6 awaits cross-part review. Don coordinates U01 Code Generation and the later formal stages.

### B6 selection fix · December 14, 2026

Local Step 7.M6 [card selection regression](construction/job-application-agent/code/b6-browser-review.md#card-selection-regression--december-14-2026) passed. The authenticated browser was refreshed for Yiyang's review. No additional provider usage, publication or formal stage change.

## B6 merge and recovery preflight · December 15, 2026

The [December 16 manual confirmation](construction/build-and-test/t1-acceptance.md#manual-validation-boundaries) supersedes the open recovery status in this historical entry.

[B6 merged](https://github.com/spectre729/info-5940-final/pull/21) as `ba73f9e`. Dennis completed the [offline backend and recovery preflight](inception/plans/prototype-team-handoff.md#denniss-recovery-preflight--december-15-2026). All 119 focused tests passed and the inspected backup restored without resurrecting the deleted profile. Automated backup cadence and the deployment recovery drill remain open. U01 code approval and formal T1 acceptance remain pending.

## Docker live demo follow-up

[Code generation plan](construction/plans/docker-live-demo-code-generation-plan.md) implemented and verified offline on macOS. [Compose runbook](construction/job-application-agent/code/docker-live-demo.md) covers fixture and operator-approved live modes. Generated code review, Windows verification, the real-provider smoke test, and formal U01 and T1 approval remain open.

### Docker USAJOBS live readiness

The [USAJOBS amendment](construction/plans/docker-live-demo-code-generation-plan.md#approved-usajobs-source-amendment) passed offline verification on macOS. The one-hour manual allowance was enrolled with one USAJOBS request and up to two Gemini attempts. Verified zero provider attempts at activation. The actual provider run and Windows verification remain pending.

### Docker GPT-6.1 Terra comparison

The [comparison](construction/plans/docker-live-demo-code-generation-plan.md#gpt-61-terra-trial-results) used two approved paid requests against the saved USAJOBS run and produced one grounded fit. The other failed evidence validation. The separate trial allowance is spent. The full local suite passed 272 tests.

### Docker Ashby live result

The [Ashby integration](construction/plans/docker-live-demo-code-generation-plan.md#approved-ashby-docker-integration) is running locally. Chrome displayed 25 real listings and verified job details and the posting link. One listed row failed normalization. The separate Ashby ledger recorded one public read and no model attempts. A [fictional demo resume](construction/job-application-agent/code/output/pdf/ashby-demo-resume.pdf) was generated and verified after the live run.

### Ashby Terra Match Insights

[Browser overlay and trial results](construction/plans/docker-live-demo-code-generation-plan.md#ashby-match-insights-results) are recorded. Mocked citations worked in Chrome. The two approved live fits failed local evidence checks. The browser displays the evaluated cards with unavailable insights, alongside the unchanged Ashby board archive. The Ashby Terra allowance is spent.

The Ashby browser now shows verified local skill overlap on both assessed cards beneath an explicit Terra-unavailable message. The protected Terra report and both original debit counts were verified after restart. Future evidence failures can be diagnosed by rule code.

### Ashby repeat search and insight coverage

The [approved Docker demo update](construction/plans/docker-live-demo-code-generation-plan.md#approved-ashby-search-and-insight-coverage) supports repeated manual board searches and Match Insights for every loaded or tracked card. Two live searches and a restart passed browser verification. The final 25 cards included 18 with cited overlap and seven with no confirmed overlap. The full suite passed 299 tests. Team review of U01 remains open.

### Docker demo employer coverage

[Cross-employer live search](construction/plans/docker-live-demo-code-generation-plan.md#approved-live-search-across-employers) was approved and verified in Chrome for both Adzuna and Greenhouse. Greenhouse returned 25 Product Engineer listings across four employers with 15 cited skill overlaps. Adzuna returned 25 across four employers. The full suite passed 300 tests. [Recorded decision](construction/plans/docker-demo-employer-search-questions.md#question-1)

[Combined demo results](construction/plans/docker-live-demo-code-generation-plan.md#combined-demo-results) are active in Docker. Chrome showed all 58 stored listings together with per-source filters and source-specific details. Browsing and filtering made zero provider requests.

The dashboard now exposes the source filter next to the results search box with All sources selected by default. Desktop and mobile Chrome verification passed.

### Docker demo session profile

The [approved session-only resume profile](construction/plans/docker-live-demo-code-generation-plan.md#approved-session-only-resume-profile) is active in Docker. A fictional PDF and TXT verified import, switching, refresh, shared-session tabs, local Match Insights, and reset on sign-out or app restart. All 303 tests passed. [Recorded decision](construction/plans/docker-demo-session-profile-questions.md#question-1)

### Docker LLM feature demonstration

The [approved LLM demonstration](construction/plans/docker-live-demo-code-generation-plan.md#approved-llm-feature-demonstration) is running in Docker. Chrome verified labeled claim extraction, fit validation, and bullet arrangement with no provider calls. The optional one-request live fit was verified against mocked provider responses. All 307 tests passed. [Recorded decision](construction/plans/docker-demo-llm-features-questions.md#question-1)

### Full app in Docker

The [full app Docker deployment](construction/plans/docker-live-demo-code-generation-plan.md#approved-full-app-docker-deployment) is running on port 8444 with encrypted macOS APFS stores. Chrome verified the full workflow with synthetic model mode. The encrypted restore, deletion replay, and collector outage drills passed. The live Compose configuration passed validation. All 308 tests passed. [Recorded decision](construction/plans/docker-full-app-questions.md#question-1) · [Full app runbook](construction/job-application-agent/code/docker-full-app.md)

The Docker app is running in [live mode with manual searches](construction/plans/docker-live-demo-code-generation-plan.md#live-activation-and-proposed-grouped-resume-review). Fictional smoke tests reached Gemini, Adzuna, and USAJOBS. The [approved grouped resume review](construction/plans/docker-grouped-resume-review-questions.md#question-1) is implemented. Chrome verified two experience groups and a wrapped bullet from a fictional live import. A separate synthetic Chrome test verified group decisions and conflicts. All 312 tests passed.

The [full-app switch to GPT-6.1 Terra](construction/plans/docker-live-demo-code-generation-plan.md#full-docker-app-switch-to-gpt-61-terra) is active on port 8444 with manual scans. A fictional live check validated four resume claims and two Match Insights citations. Mocks verified search planning and bullet ordering. Both provider overlays validated and all 316 tests passed.

The [Accept all resume claims](construction/plans/docker-live-demo-code-generation-plan.md#accept-all-resume-claims) action is active. Chrome verified selection across sources, preserved decisions, and required conflict resolution before confirmation. All 316 tests passed.

The [Quick job summary](construction/plans/docker-live-demo-code-generation-plan.md#quick-job-summary) is available in the full Docker app. Chrome verified the role excerpt, current fit labels, and earlier-profile handling. All 316 tests passed.
