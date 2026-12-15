# B6 browser review

December 14, 2026 · U01 Code Generation, step 7 · Local review pending

Yiyang Cheng (yc3259) took over the frontend from Alyssa Cohen. Dennis Chen owns the [backend and delivery integration](../../plans/job-application-agent-code-generation-plan.md#b6-backend-and-delivery-handoff). The personal branch `yiyang/b6-frontend-integration` starts at Dennis's `f3241ee`, which contains main `ea85368`. No database, dependency, lockfile, production storage or provider-default changes.

## Review the local preview

Use only synthetic content. The preview launches a disposable Chrome context and a temporary loopback HTTPS server. It starts with a synthetic confirmed profile, signs in using the real one-time exchange and replays local job records. No model credentials, job sources, external requests or SMTP are needed. Keep the preview window open during review. Closing it ends the preview. Restart for a new session after sign-out or expiry. Do not trust the temporary certificate globally.

1. In Discover, choose **View sample posting** on Product Data Analyst. Check the fictional employer and local-only message. Press Escape and check that focus returns. Inspect the two cited skills. Expand the confirmed source and listing evidence. Compare Job details and verify unknown work authorization.
2. Open Resume bullets. Preview and reject an order, then preview again and accept. Save the job. Paste another job with a synthetic URL. In preview mode use **View saved description**. Return to Saved jobs to check the earlier order and sample posting. Opening and closing the posting should leave the status unchanged. Select Applied separately to test that decision.
3. In Profile, edit or import a complete replacement. Try two text resumes containing conflicting graduation lines and a pasted claim. Discard one draft, then correct and confirm another. Earlier explanations require a new scan.
4. In Settings, inspect delivery, health, recovery limitations and the deletion warning. The preview has no relay. Sign out last.

## Reproduce

Use the locked Python 3.12 environment with dev dependencies, Chrome, OpenSSL and a separately provisioned Node installation that resolves Playwright. From the repository root, run `node tests/integration/browser_journey.cjs --preview` for review or omit `--preview` for the automated journey. The preview defaults to port 8765. Set the process environment variable `B6_PREVIEW_PORT` to use another available port, such as 8768 for this revision. The automated journey uses port 8767. The [browser driver](../../../../tests/integration/browser_journey.cjs) accepts the temporary certificate only in its isolated context and restricts requests to the test origin. The [fixture process](../../../../tests/integration/browser_preview.py) uses temporary SQLite stores and a synthetic audit sink. It is for testing only. On the provisioned macOS host follow Dennis's launch instructions and open the printed HTTPS origin with the terminal code. The bootstrap expires in two minutes, and the authenticated session lasts one hour.

Run `uv lock --check --offline` and `.venv/bin/python -m pytest -q` on a supported Unix host. The Windows-only portable run used this command with the test adapter confined to that process.

```powershell
.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'tests/integration');import browser_preview;browser_preview.windows_test_adapter();import pytest;sys.exit(pytest.main(['-q','--tb=short','-k','not test_collector and not test_private_volume_requires and not test_audit_cannot_use']))"
```

## Implementation and evidence

| Stories | Browser behavior and evidence |
|---|---|
| US-01–03 | Multiple text or PDF files, paste, preferences, evidence, conflict decisions, correction, rejection, draft discard and versioned confirmation. Chrome exercised two text resumes and pasted text. PDF parsing remains covered by existing service tests. |
| US-04–08 | Live, fixture and pasted scan controls use Dennis's authenticated endpoints. Scan polling, source errors, age, eligibility, evidence links, fit citations and profile invalidation appear separately. Live model configuration does not prove an actual call. |
| US-09–11 | Search, filters, four explicit statuses, status revisions, retained jobs across scans, in-app results, opt-in settings and independent email outcomes. The new read-only `GET /api/tracked` selects the latest stored card per decision under the active profile transaction. No browser-side store holds job data. |
| US-12 | Chrome exercised preview, reject, accept, subsequent lookup through Saved jobs and retained original wording. The server resolves the selected listing and validates each decision. |
| US-13–17 | Session and CSRF controls, local evidence, explicit deletion, redacted errors, stale history, health and delivery. Health now reports latest scan state and model mode. The current server does not supply last verified backup or restore telemetry. Settings reports unavailable evidence. No backup assurance or live alerting claim. |
| US-18 | Local HTML, CSS, SVG and JavaScript use labeled controls, visible focus, stable test selectors and text states. Chrome exercised keyboard focus, Escape, mobile detail navigation and horizontal overflow checks at 320, 390, 768, 820, 1100 and 1440 pixels. |

### Verification limits

- Windows, CPython 3.12.15, Chrome 158, Playwright 1.62.1. The synthetic Chrome journey passed. It used real HTTP endpoints, session cookies, CSRF, storage and B2–B5 services with deterministic provider responses. Browser-only overrides exercised timeout, stale and partial results, unavailable explanations, failed and interrupted scans, no reports, disabled model, relay availability, failed email and expired sessions. Expected 401 responses covered anonymous startup, a bad token and simulated expiry.
- The portable regression run passed 183 tests, including the HTTP contract tests, new tracked-history tests and B4–B5 integration. Six Unix access and collector cases were excluded. One Starlette TestClient deprecation warning remains. The native Windows collection failed on `fcntl`. Windows substitutes cover Unix imports, signal constant, volume checks, no-follow creation and directory sync. File sync used writable handles. The initial backup failures were isolated to the Windows harness and sandbox. The final run used real NTFS hard links outside file isolation. The offline lock check passed.
- The existing Hypothesis checks and explicit revision and history examples ran together. The server continues to enforce authentication and origin checks. No provider-supplied HTML is rendered. Production TLS trust, volume and collector enforcement, actual recovery status, native Unix regressions, real providers, large-workload timings and full accessibility review remain separate checks. No formal extension certification, T1 result or AI-DLC stage approval is recorded.

## Posting revision evidence

December 14, 2026 · [Step 7 amendment](../../plans/job-application-agent-code-generation-plan.md#b6-posting-revision) · [Yiyang’s local implementation approval](../../plans/b6-posting-design-questions.md#question-1)

- The [selected job](../../../../src/app/static/job.js) now displays source information, the initial destination host and a supplied closing date when available. A single decision controls both opening and copying the validated URL. The link stays available across all three tabs. The catalog identifies the source on each card. No new backend endpoint, schema, authentication behavior or provider mapping was needed.
- Fixtures always open a local sample, including records containing a URL. Pasted content in the isolated preview stays local. Only the ordinary app offers **Copy link** and new-tab navigation for eligible external HTTPS destinations. Missing, HTTP, loopback, malformed or credential-bearing URLs fall back to the saved description. The app cannot verify that an external destination will accept an application.
- The [Chrome journey](../../../../tests/integration/browser_journey.cjs) passed twice consecutively after a test timing correction. One earlier run clicked Sign out during the initial Settings refresh. The test now waits for the health panel and completion of that refresh. Expected 401 responses cover unauthenticated startup, an invalid token and simulated expiry.
- The automated preview journey exercised source labels, sample and saved-description dialogs, keyboard focus return, explicit Applied persistence after reload, saved bullets and mobile navigation. Stale and partial results were injected in the test browser. The test exercised the regular application’s posting controls on a separate headless page by substituting its shell mode and the source fields of a stored card. It intercepted the new tab locally and used a clipboard double. No employer was contacted and the system clipboard was neither read nor written.
- Each run checked 448 generated destination combinations, including fixture precedence, malformed schemes, hostnames and query or fragment preservation. Additional examples covered misleading domain suffixes, Adzuna snippets, USAJOBS summaries, copy success, denied and absent clipboard APIs, delayed responses after changing selection, no opener or referrer, unchanged decision revision, and retention of the selected job, filter, tab, scroll position and accepted order. Posting controls were checked at 320, 390, 768, 820 and 1440 pixels.
- Windows regression rerun after the revision passed 185 tests with the six Unix-only exclusions described above and the same TestClient warning. This includes the [HTTP tests](../../../../tests/integration/test_browser_journey.py) for both shell modes and preservation of the original pasted URL after saving and rescanning. The separate 136-test unit, property and discovery run without the additional B6 adapter overlaps that total. B4–B5 integration ran in the portable suite. The offline lock check and package compatibility check passed. The dependency audit found no known vulnerabilities in the packages it checked and skipped the unpublished local project.
- These results do not establish live navigation, real clipboard permission behavior, native Unix safeguards or formal T1 acceptance. For rollback, restore the pre-amendment B6 posting controls, templates, styles and tests together. No stored data changes are required.

## Review and rollback

Compare the personal branch with Dennis's commit for frontend-only review. If Dennis's commit has not landed on main, a comparison with main also includes his changes. Revert the frontend changes as a unit to return to his API-only version. Existing profiles and decisions remain in the same schema. No migration is required. Don coordinates formal U01 code approval. All 49 acceptance criteria remain pending for T1.

## Question 1

After reviewing the revised B6 preview, including the local sample posting, what feedback should guide the next step?

A) The local frontend is ready for independent team review.

B) Revise the frontend before team review. Describe the requested changes.

C) Other (please describe).

[Answer]:

This is local preview feedback only. Git submission requires separate explicit authorization.

## Manual Windows review evidence

December 14, 2026 · [Approved steps 7.L1–7.L7](../../plans/job-application-agent-code-generation-plan.md#b6-windows-live-review). Local work only. The original synthetic preview is unchanged.

- **7.L1 partially verified.** The application imports on Windows after scoping the Unix lock import to its listener. Tested a DPAPI round trip on dummy input. The protected directory belongs to the user. The bundle grants access only to the user but has Administrators as owner. The strict owner check blocked startup. No ownership or permissions were changed. The required operator grant, trusted local certificate and private key, independent receiver and durable live ledger are unprovisioned. Encrypted storage, recovery separation, provider terms, free access, remaining quota and disabled billing lack verification.
- **7.L2–7.L5 implemented locally.** The isolated router shares session and request protection, with a fixed synthetic profile and a one-time manual command. No normal scheduler, extraction, planner, mail or arrangement endpoint is registered. The append-only attempt store debits before sending, requires a matching independent receipt and denies reuse. Local doubles exercise the receipt contract. Separate-identity pipe deployment, production ACLs and trusted TLS still require operational verification. Regular product policies are unchanged. The browser reuses listing, link and decision controls.
- **7.L6 offline checks.** The Windows portable suite passed 196 tests, including B4–B5, with six Unix-specific exclusions and one Starlette deprecation warning. Three restore tests initially failed where the sandbox denied NTFS hard links. The same suite passed with authorized filesystem access. The lock and dependency checks passed with offline no-cache mode. A stored timestamp parsing error found in the new test was corrected and retested.
- **Chrome.** The existing synthetic journey passed with 448 URL cases and an intercepted navigation. The new [review driver](../../../../tests/integration/review_browser.cjs) passed in locked and simulated modes. The simulated flow covered cancel, one confirmation, usage display, HTTPS target, Applied, reload, mobile width and logout. The interactive window was opened on port 8771 using an isolated pinned certificate and the real one-time sign-in flow. It has no provider access or private ledger. The displayed four is a policy ceiling.
- **7.L7 pending.** Zero real requests initiated by the agent. No real posting, key validity, model fit, per-account allowance, actual charge or provider response has been verified. No execution evidence for T1. Preserve all ledgers and close only the review process for rollback.

The offline regression command above still applies. Run `node tests/integration/review_browser.cjs` for the locked path and append `--mock` for fully simulated responses. The temporary simulated ledger is isolated from all real usage. The owner-only Windows preflight, collector provisioning and cross-platform setup are not complete teammate setup instructions.

## December 14 Windows activation check

Yiyang relayed Dennis's confirmation of free-only source access, sufficient Gemini capacity and disabled Gemini billing. The local current-user DPAPI funding envelope binds this confirmation to the encrypted bundle and fixed authorization. Only Yiyang's manual search may spend at most one Adzuna, one USAJOBS and two Gemini attempts. Failed and uncertain attempts count. No live API calls were made. Account validity, account-wide remaining balances and live outcomes were not measured.

**Completed locally.** Corrected the bundle owner while retaining its user-only permissions and ciphertext. Repaired the strict ACL preflight for PowerShell environments where Get-Acl module loading failed. Verified owner, encrypted key and certificate pairing, current-user decryption and funding limits. Created an external loopback-only non-CA leaf and signing request with an encrypted key and DPAPI-protected password. No system trust changes. Chrome opened an authenticated, read-only check at loopback HTTPS port 8772, with the reviewed certificate pin, synthetic candidate and confirmed funding status. The isolated window has no live dispatch capability.

**Data-use checks.** Reviewed the public terms without querying any provider API.

- [USAJOBS terms, sections 1–4](https://developer.usajobs.gov/guides/terms-of-service) permit reuse of public announcement data but prohibit transferring or sharing API credentials. The supplied registration was presented as a team credential. Require a registration valid for this operator or explicit OPM confirmation of the intended organizational arrangement before use. Never exchange key material through chat. The registrant should review the exposed credential, rotate it and follow OPM incident notification requirements where applicable.
- [Adzuna permitted use and obligations](https://developer.adzuna.com/docs/terms_of_service) distinguish academic evaluation from ongoing use. Verify a current evaluation window or applicable license, allowed processing and linked ad attribution before use. Free access alone does not establish dates or rights to forward content.
- [Gemini terms, use restrictions and unpaid services](https://ai.google.dev/gemini-api/terms) limit permitted use and prohibit personal, sensitive or confidential inputs on the unpaid service. A synthetic profile does not sanitize real listing text. Require an eligible use and territory, rights to submit the data, and a verified filter or human review before transmitting listing evidence. No real listing has been inspected.

**Deployment blockers.** All three local volumes were on the same physical disk with BitLocker protection off. No verified alternative encrypted storage, independent recovery target or protected checkpoint was available. The default local TLS handshake rejected the self-signed leaf with verification code 18. Use a trusted loopback certificate for the prepared key. Provision the isolated audit receiver under an independent identity with restrictive pipe permissions and durable protected receipts. Verify backup and rollback rejection. Only then may an authorized operator issue the bound, expiring grant and provision the live ledger once. Never infer clearance from the funding record or initialize an unwitnessed ledger. No active grant or usage ledger exists.

**Evidence.** Twelve focused offline tests passed. The portable regression suite passed 197 tests, with six Unix exclusions and one Starlette warning. The new case demonstrates that offline funding evidence cannot dispatch, reset limits or create an active ledger. Rejected altered limits, bundle mismatches, enabled billing and non-manual policy. Steps 7.L1 and 7.L7 remain open. No T1 outcome or team approval is implied.

## Adzuna-only offline review

December 14, 2026. Yiyang confirmed the Adzuna evaluation period and permitted academic use. The initial Windows review now permits at most **one Adzuna, zero USAJOBS and two Gemini attempts**. The app ignores the superseded funding envelope. A reduced DPAPI envelope was bound to the same authorization and unchanged credential bundle after verifying no active grant or ledger. Only the Adzuna and Gemini credentials are returned to the review. The regular product retains its original adapters.

The review selects at most two distinct eligible Adzuna observations. It sends only recognized skill labels and synthetic claims for fit. The explanation maps those terms back to local evidence. Unrecognized snippets stay visible without an evaluation. The fixed vocabulary can miss relevant experience. No model assessment establishes eligibility or a completed application.

| Offline check | Observed result |
|---|---|
| Focused Windows review tests | 15 passed. Includes no USAJOBS dispatch, zero calls before confirmation, bounded Gemini inputs, duplicates, rate limiting, empty results, unavailable models, retries prohibited, restarts, race and rollback checks. |
| Portable regression | 200 passed. Six Unix cases excluded using the documented test adapter. One Starlette deprecation warning. Offline lock and package compatibility checks passed. |
| Chrome review | Locked path and stubbed search passed. Simulated posting opened in an intercepted tab with no opener. Status remained unchanged until manual Applied. Reload, saved decisions, three-attempt display, mobile width and logout passed. An initial logout timing failure was resolved by waiting for the workspace to be interactive before signing out. |
| Synthetic preview | Existing browser suite passed, including 448 generated URL cases and one intercepted navigation. Restored the local preview on port 8768. The Adzuna-only authenticated readiness window opened on port 8774. |

**Live evidence pending.** Zero live requests by the agent. No real listing, link destination, model answer or Applied decision was observed. No active grant, ledger initialization, additional quota or budget reset. The [academic deployment revision](../infrastructure-design/academic-demo-amendment.md) awaits approval. Keep the original Windows activation checks in effect until then.

## Academic launch verification

December 14, 2026 · [Option A approval](../../plans/b6-academic-demo-questions.md#question-1) supersedes the previous locked status for the isolated demonstration only.

**Implementation.** The [launcher](../../../../scripts/windows-review.cjs) verifies the exact local certificate, IP, validity and port. The pinned Chrome context accepts only the local review origin. A deliberate click on a validated posting or linked attribution opens a separate browser with normal certificate trust. The authentication exchange retains the single-use bootstrap, secure cookies, CSRF, origin and expiry checks. No global certificate changes.

The [local broker](../../../../src/app/academic_review.py) holds the independent receipt store. A [restricted worker](../../../../src/app/foundation/restricted_worker.py) serves HTTPS with Administrators access disabled. The private inherited pipe accepts bounded JSON messages. DPAPI protects the grant and event payloads outside Git. Files are user-only. The protected collector directory grants access to Administrators and SYSTEM. Redacted events carry 90-day minimum retention markers and no automatic deletion. No claim of 90 days elapsed or independent disk recovery.

**Observed verification before provisioning**

- The restricted worker was denied read, write, append, delete, ownership and permission changes to the collector file and directory. Initial worker startup failed with a Windows token default permission issue. Setting an explicit user owner and startup permissions on the restricted token resolved it. A disposable encrypted ledger retained a failed reservation on reopen and rejected a stale copy.
- The isolated synthetic Chrome run rejected negative certificate, port, identity and expiry checks. It exercised sign-in, cancellation, an explicit mocked search, posting-click gating, Applied and reload. No live network transport in this rehearsal. The original synthetic and locked browser suites passed, including 448 generated URL cases. No real external posting was opened.
- Seventeen focused tests passed. The portable regression suite passed 202 tests with six Unix-specific cases excluded and one Starlette deprecation warning. Offline dependency lock and installed-package checks passed. Tampered or missing receipts, grant changes, duplicate provisioning and stale ledgers failed closed.
- Revalidated the protected team funding conditions, key formats and Adzuna evaluation confirmation offline. These are recorded team assurances. No provider account inquiry, independent quota check or live key validation.

**Actual activation.** Provisioned once at approximately 21:47:59 UTC. The grant expires December 15, 2026 at 21:47:59 UTC. Verified grant digest and receipt continuity. At startup the only ledger action was provisioning. The authenticated interface at loopback HTTPS port 8775 showed an enabled review control, one Adzuna and two Gemini attempts available and zero USAJOBS permission. The launcher submitted zero searches. The session expires after one hour. Restart with the existing grant only. Never provision again to recover from expiry or interrupted activity.

**Pending manual observation.** Yiyang selects **Review live search**, inspects the disclosure and selects **Run live search once** when ready. Inspect the actual source outcome, cited match, HTTPS destination where available and separate manual Applied decision. A failed or uncertain attempt counts. An empty response is valid. No automatic retry or fallback. Real results and usage after the user's action are unobserved. Preserve protected records when stopping. Device loss may lose results and must block further use.

## First manual Adzuna run

**December 14, 2026 · 21:50:59 UTC.** Yiyang triggered the search. The protected ledger and receipts agreed on all five events. One Adzuna attempt succeeded at the request layer. The saved scan failed with three validation skips, zero cards and no last-success watermark. Gemini used 0 of 2 attempts and USAJOBS used 0 of 0. The run is closed. The two unused fits remain locked. Live matching, original-link navigation and Applied behavior were unobserved. This supersedes the pending manual observation above.

### Why the scan failed

1. [Source decoding](../../../../src/app/discovery/sources.py) returns a page even when every row fails. The Adzuna adapter requires a redirect field despite the optional posting URL. A missing company maps to unknown while a null company fails. A JSON integer fails the strict string ID check.
2. [Windows review](../../../../src/app/windows_review.py) marks the attempt successful when the page returns. Then `safe_record` checks the entire serialized posting, including the original redirect, for protected values and parameter names across decoding passes. URL canonicalization for identity does not remove tracking data from this check.
3. The skipped count adds decoder rejects and rows discarded after decoding, including any excess over three. With zero cards and three skips, no posting reached deduplication or fit selection. A missing skill match alone would leave a card. The report contains no row payloads or separate reason counts. No exact live field or original listing can be recovered from it.

[Adzuna Search API example 2](https://developer.adzuna.com/docs/search) shows a string ID, nested display names, a description snippet and a redirect with `utm_source` and other query fields. A common tag matching the configured application ID could suppress every otherwise valid row. The example does not establish the tag value in this run. Integer IDs and null fields are defensive test variations.

### Offline reproduction

[25 synthetic cases](../../../../tests/fixtures/adzuna-review-cases.json) use a base object with shallow field replacements followed by optional omissions. Substitute dummy ID and key strings only, including a twice percent-encoded ID variant. Run each through `_decode` and then `safe_record` with dummy credentials. **Current results** were 10 decoder rejections, 7 protection rejections and 8 accepted rows. Proposed outcomes describe future assertions. “Linked” preserves the exact safe HTTPS URL, “local” keeps the card without a destination and “reject” discards the row.

Three distinct synthetic records per page went through `discover` with in-memory mock transport and ledger. Titles and IDs varied by position. The first series used text without skill terms to isolate ingestion. Every mock source attempt succeeded.

| Synthetic page | Decoder rejects | Total skipped | Cards |
|---|---:|---:|---:|
| Unrelated source tag, HTTPS or HTTP | 0 | 0 | 3 |
| Tag equals dummy app ID, plain or twice encoded | 0 | 3 | 0 |
| Protected key in redirect | 0 | 3 | 0 |
| Integer IDs, null companies or missing redirects, each tested separately | 3 | 3 | 0 |
| Clean, matching tag, null company | 1 | 2 | 1 |

With Python and SQL restored, the clean page reached two simulated fit attempts. The matching-tag page reached zero. The mixed page reached one. Simulated model failures left all accepted cards available. No external traffic or real ledger writes occurred during these experiments. These are pre-change observations. [Proposed correction](../../plans/job-application-agent-code-generation-plan.md#adzuna-validation-correction) awaits approval.

## Adzuna correction verification

December 14, 2026 · [Decision A](../../plans/b6-adzuna-validation-questions.md#question-1). Steps 7.V1–7.V3 verified offline before extending any real allowance.

- **Regression matrix.** [All 25 cases](../../../../tests/fixtures/adzuna-review-cases.json) now have executable assertions in [the review tests](../../../../tests/integration/test_windows_review.py). Nine preserved the exact clean HTTPS link, eight retained a safe posting without exposing a destination and eight rejected the row. Missing both source ID and safe URL fails closed. Tests also covered mixed batches, page overflow, ID stability and protected values after repeated encoding.
- **Data handling.** The opt-in Adzuna decoder checks factual fields independently and then checks the complete posting with its proposed destination. An unsafe link is discarded before deduplication, persistence and display. Only safe evidence can produce a fit. No attribution parameters are rewritten. Aggregates distinguish returned and usable rows, malformed data, protected content, overflow and unavailable links. Older reports retain their combined count.
- **Windows regression.** 236 passed with the documented test-only adapter and six Unix-specific exclusions. One Starlette TestClient deprecation warning remains. Three restore tests initially failed in the restricted filesystem sandbox. Two complete reruns with standard Windows filesystem access passed including those tests. No recovery code changes. Offline package and lock checks passed.
- **Browser.** The mixed-page mock displayed two usable rows, one protected rejection and one withheld link. Verified local description controls without external navigation, an intercepted HTTPS posting, Applied persistence, reload, mobile width and logout. The simulated second run showed 3 of 4 remaining before confirmation and 0 of 4 after three simulated attempts. The locked path and synthetic journey passed, including 448 generated link checks. The isolated Windows worker passed TLS, access isolation, rollback and mock Chrome checks.
- **Limits.** Disposable ledgers covered repeated authorization, simultaneous claims and reservations, failure, uncertain dispatch, restart and rollback. A first-run success cannot unlock a second-run fit until the second source request succeeds. No third claim or replacement fit slots. Real source and model outcomes remain unverified.

## Second manual launch

December 14, 2026 · After successful offline checks, appended one protected extension. Confirmed byte-for-byte preservation of the original five ledger events, five receipts and grant file. The original expiry remains December 15 at 21:47:59 UTC. The first failed report is preserved in the event history. The cumulative cap is two Adzuna and two Gemini attempts with USAJOBS disabled.

The pinned Chrome launcher signed in on loopback port 8775, confirmed zero blockers and verified an enabled **Review live search** button with 3 of 4 attempts remaining. A post-launch read-only reconciliation matched six events and six receipts, one prior successful Adzuna request, no second claim and zero fits. No live dispatch by the agent. Yiyang alone may confirm the second search while the session and grant are valid. Results, destination availability, grounded recommendations and manual Applied remain pending observation.

## Original Adzuna destinations

December 14, 2026 · [Current design](../functional-design/frontend-components.md#b6-posting-access) and [Step 7 amendment](../../plans/job-application-agent-code-generation-plan.md#original-adzuna-destinations). The user authorized the change after the second manual run. Earlier HTTPS-only descriptions reflect the earlier implementation.

**Second live run, before this amendment.** The saved report at 22:11:03 UTC was partial. Three Adzuna rows returned, three usable, zero rejected and three destinations withheld. Neither the cause for each withheld link nor the URLs survived. Both Gemini attempts failed. The protected ledger showed two Adzuna successes, two Gemini failures and no USAJOBS use. All 14 receipts matched. No remaining allowance. Existing cards cannot be retrofitted with verified links from that response. No URL was guessed or recovered.

**Implementation.** The Adzuna application ID may appear in tracking and query fields. Credential checks still protect actual keys, including encoded values. The interface renders the raw redirect as selectable text, uses it unchanged as the native link attribute and copies the same string. The browser handles navigation and subsequent redirects. HTTP is preserved and lacks transport encryption. An external site or the browser can still change the final address. No new confirmation, automatic visit or status change. The local app continues to use pinned HTTPS. Only offline mock transports substitute destinations.

**Offline results.** The 25 revised cases retained 12 original links, including HTTP and plain or encoded attribution IDs, kept five local descriptions and rejected eight invalid or protected rows. Additional tests covered duplicate and escaped parameters, fragments, long redirects, scheme case, secret echoes and executable schemes. The Windows suite passed 246 tests using the documented adapter. Six Unix-specific tests were deselected. One Starlette deprecation warning remains.

Chrome passed the 448 generated classifier cases, the synthetic journey, locked state and isolated launcher rehearsal. In the simulated second run the original HTTP address matched visible text, the anchor attribute, the clipboard test double and the saved view. Copying made no visit. One click opened a native tab with no opener or referrer. Applied remained a manual action. No real posting or employer redirect was visited. The authenticated launcher reopened the existing closed run. No new provider dispatch.

## Discover redesign and team handoff

December 14, 2026 · Yiyang Cheng (yc3259) integrated the [approved Discover flow](../functional-design/frontend-components.md#discover-journey) with Dennis Chen's backend and delivery work. The branch includes Dennis's original commit. Don Seo coordinates the independent review and formal workflow.

### Rehearsal

1. Use the locked Python 3.12 dev environment, Chrome, OpenSSL and Node with Playwright as described above. Run `node tests/integration/browser_journey.cjs --preview` from the repository root for a synthetic candidate and fictional jobs. No provider credentials or active allowance are needed. Sign-in uses the same session and origin checks. Only the dedicated test launcher handles the one-time code.
2. Open Profile to inspect the confirmed resume. To practice import, replace the sources with synthetic PDF, TXT or pasted content, review the claim decisions and confirm. Conflicting evidence must be resolved first. Full-app import and live matching require configured services. The academic Windows session keeps its synthetic profile read-only.
3. In Discover, use Sample Search with empty fields or try SQL and Seattle. Sample matching uses shared terms from confirmed claims. Inspect both sources of evidence. Open a sample posting, set Applied manually, then verify the choice under Saved jobs. Sample decisions in the isolated academic worker last only for that process. Full-app decisions use normal persistence.
4. For simulated provider responses run `node tests/integration/review_browser.cjs --mock`. The mock tests cancellation and then one confirmed request. Live Search sends bounded role keywords and optional location. Sample Search cannot fall back to that path. Original Adzuna links retain scheme, public attribution and redirects. Opening or copying never marks Applied.
5. Settings → Developer Settings contains availability and diagnostics. The isolated worker shows cumulative remaining calls and attempts. The current Windows allowance remains spent. No additional live test was requested or performed.

### Evidence

- Windows offline regression passed 248 tests including all 25 Adzuna cases, B4–B5 and the new profile, search, ticket and sample-isolation checks. Six Unix-only cases excluded by the adapter described above. One Starlette deprecation warning remains.
- Authenticated mock and locked browser journeys passed. Covered search filters, local evidence, keyboard actions, native new tab and clipboard, saved decisions, settings-only counters, model and empty-state fallbacks. The full synthetic browser journey passed with 448 generated URL cases and widths from 320 to 1440 pixels. An initial empty-report rendering failure was corrected and rechecked.
- The two earlier live runs used all authorized attempts. The second retained three jobs without destinations and both model calls failed. Offline coverage verifies the corrected behavior against synthetic responses only. Live model quality and real posting availability remain unverified. No previous links were reconstructed.
- User approval covers the redesign and PR submission. Independent cross-part review, merge, T1 and formal stage progression are separate. Roll back the application revision if necessary while retaining protected receipts, counters and local data. Never reprovision a grant as part of rollback.

A subsequent repeated browser run exposed a race between the test harness's catch-all route and its local fault injection during reload. Limited the offline context guard to external requests, leaving local requests to the targeted test handlers. Both consecutive full Chrome reruns and the locked and mocked review drivers passed. No live provider traffic. The staged change set was checked locally against the protected provider values without printing them.

## Card selection regression · December 14, 2026

The empty recommendation notice is prepended after initial selection. On later clicks the old loop treated its text node as a button and threw after invalidating the previous details request. The resulting stale response could no longer clear Loading. The offline manual Chrome scenario reproduced the setAttribute exception before the fix.

In `src/app/static/jobs.js`, each render now registers only the actual card and its open button for each visible entry. Selection and mobile focus use these references. Rendering clears the registry, including when filtering removes every card. The existing selection token still rejects obsolete detail responses.

### PR 21 regression

Run `node tests/integration/review_browser.cjs --mock` with the existing offline browser prerequisites. Save the supported sample jobs and switch to All jobs. The regression checks three different cards, a late response, a failed detail request, filter clearing and mobile focus restoration. In an isolated copy of the PR, this scenario failed on the original selection loop and passed with the fix. The locked preview also passed. No live credentials or external provider requests are required.
