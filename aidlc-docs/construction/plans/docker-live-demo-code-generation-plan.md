# Docker live demo code generation plan

Status: implemented and verified offline on macOS. Dennis owns the launcher and integration checks. A teammate verifies the same setup on Windows. Don coordinates any change to the shared U01 acceptance scope.

This U01 B6 follow-up covers the reproducible demo in US-18 and the live discovery path. The demo uses a fixed fictional candidate and public Adzuna postings, with Gemini explanations and SMTP disabled. The native launcher remains available for the full private-data workflow. This demo does not provide evidence for NFR-04 recovery or the full private-profile lifecycle.

## Steps

- [x] Verify local Docker readiness. Docker Engine 29.5.3 and Compose 5.1.4 responded, and a cached Debian container started as UID 10001 with networking disabled on Apple Silicon. Review the existing authenticated browser entry point, review transport, request budget, and collector.
- [x] Add a separate Linux launch entry point in `src/app/docker_demo.py` and Docker build and Compose files under `docker/demo/`, with a root `.dockerignore` that excludes credentials, private configuration, certificates, and local state. Build from the existing Python lock. Publish the authenticated HTTPS endpoint to host loopback. Mount the operator's certificate and key as runtime secrets. Keep the app and audit receiver unprivileged under distinct UIDs, with the receiver's journal outside the app's mounts.
- [x] Reuse the existing browser session, manual review, job normalization, matching, and pre-dispatch accounting. Start in fixture mode. Keep live dispatch locked until explicitly enabled for a separately approved account and allowance. Offer a single manual Adzuna search and at most two Gemini attempts, with no retries or background discovery. Read provider credentials from runtime secret files. Keep the Windows allowance in its existing ledger. Fail closed on missing credentials, audit receipts, or verified budget state.
- [x] Add focused regression checks under `tests/integration/` and extend existing property checks where needed to cover the Linux budget and receiver boundary. Verify fixture launch without credentials, denied access to the receiver journal, safe failure, concurrent manual starts, restart, stale state rejection, and mocked public listings with grounded explanations. Record the Hypothesis seed. Build and smoke-test on this Mac. Record Windows verification as pending until a teammate or runner reproduces the clean setup.
- [x] Document Compose startup, first sign-in, TLS and runtime secret setup, stopping the demo, and its data and recovery limits. Record results in the U01 plan and audit. A live smoke test uses fictional profile text and runs only after an authorized allowance is available.

The build and fixture verification can run while the team arranges Windows verification or an eligible live provider account. Live verification depends on both the offline checks and the approved allowance.

## Evidence

The [Compose runbook](../job-application-agent/code/docker-live-demo.md) documents local setup. All 258 tests passed on macOS using Hypothesis seed `5940`, with one Starlette TestClient deprecation warning. The Docker smoke verified HTTPS, single-use sign-in, sample search, the read-only audit socket directory, and journal access isolation. The live profile started locked, opened after enrollment with disposable fake credentials, retained its verified allowance after restart, and locked when the receiver stopped. A restart race found in the first run was corrected by checking receiver availability during review rather than only on app startup. No provider requests were made. The fixture containers were left running.

Security evidence covers loopback TLS, scoped runtime secrets, least-privilege containers, separate receipt storage, and fail-closed dispatch. The demo keeps fictional and public records, so private-data storage and production access logging were outside this verification. Resiliency evidence covers container restarts, receiver outage, and rollback rejection. Full disaster recovery and multi-host availability do not apply to this setup. Property checks ran with the recorded seed alongside the Docker integration cases.

Windows clean-checkout verification and the actual approved live provider smoke test remain pending.

## Approved USAJOBS source amendment

The account owner approved Gemini and reported a limited Adzuna balance. Preserve the current Adzuna allowance state. The existing USAJOBS adapter passed an authenticated search during preflight, and the registered email and API key are present locally. [Preflight](/Users/dchen/Code/info-5940-final/aidlc-docs/inception/plans/prototype-team-handoff.md:44) · [USAJOBS authentication](https://developer.usajobs.gov/guides/authentication)

- [x] Add a USAJOBS source option to the Docker review only. Bind the chosen source and model to the local credential approval and receipt ledger. Load only its credential files, and keep the existing Adzuna and Windows allowance histories readable under their original policies.
- [x] Reuse the USAJOBS search adapter and grounded explanation pipeline. Allow one manually confirmed USAJOBS request and up to two Gemini attempts, with zero Adzuna requests and no retries. Verify the alternate route, source labels, request caps, and stale-state rejection with mocked responses.
- [x] Verify the Compose setup offline. Enroll and expose the manual live search after the USAJOBS allowance is approved.

Greenhouse and Ashby follow as employer-board integrations. Each needs a board list plus normalization and deduplication across employers. [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html) · [Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api)

The macOS Compose smoke passed with dummy credentials, including restart and receiver outage. All 260 tests passed with Hypothesis seed `5940` and the existing Starlette TestClient warning. The real USAJOBS and Gemini runtime credentials were then loaded without being printed. The one-hour USAJOBS allowance is active with zero spent attempts. The first provider request awaits manual confirmation.

### First manual live result

The local Docker ledger recorded one successful USAJOBS request, three usable cards with zero rejected rows, and two failed Gemini fit attempts. The saved report is partial with two unavailable explanations and one unevaluated card. The three-attempt allowance is spent. This run verifies live listing retrieval and leaves Gemini matching unverified. The redacted container log did not retain the failure categories needed to separate provider and response-validation failures.

### Approved Gemini diagnostics follow-up

- [x] Log safe Gemini HTTP outcomes and distinguish response envelope, output schema, and evidence validation failures. Preserve the existing dispatch, retry, and allowance policies.
- [x] Verify mocked HTTP 503, malformed responses, output validation, and redaction. Rebuild Docker and verify the saved run remains available without consuming provider quota.

All 266 tests passed with Hypothesis seed `5940` and the existing Starlette TestClient warning. HTTPS returned 200 after the Docker rebuild, and an in-container mock recorded HTTP 503 without the test key or response body. The saved USAJOBS report and three original debits survived the restart. The one-run allowance remains spent.

### Approved GPT-6.1 Terra comparison

- [x] Verify the requested model and account visibility. The authenticated model metadata endpoint returned HTTP 200 for `gpt-6.1-terra`. No generation request was made. Standard pricing is $1 per million input tokens and $5 per million output tokens. [Model documentation](https://developers.openai.com/api/docs/models/gpt-6.1-terra) · [Pricing](https://developers.openai.com/api/docs/pricing)
- [x] Add a separate OpenAI fit trial through the Responses API with the existing evidence validator and redacted diagnostics. Reuse up to two eligible listings from the verified saved USAJOBS report. Send only the existing fictional candidate claims and recognized job skill labels. Use strict structured output for the fit, a 512-output-token limit per attempt, and no API tools.
- [x] Keep a separate protected allowance and report bound to the model, key, and saved-run identity. Permit up to two manual OpenAI attempts, with zero source requests, zero Gemini requests, and no retries. Leave the original USAJOBS report and spent Gemini allowance available for comparison. Extend the spend journal and Docker setup only where needed to support the independent trial.
- [x] Verify success, refusal, HTTP errors, malformed output, evidence rejection, credential redaction, and the two-attempt limit with mocked responses. Check the Docker trial using mock transport before enabling any billable call.
- [x] After explicit approval of the paid trial, mount only the OpenAI key needed by the trial, verify the protected allowance, and check the result of the bounded run.

The approved no-charge Gemini trial does not carry over to OpenAI. Generation approval covers only the two capped requests described here.

#### GPT-6.1 Terra trial results

All 272 tests passed with Hypothesis seed `5940` and the existing Starlette TestClient warning. The container mock used the saved USAJOBS archive and confirmed the two-request cap. The approved paid trial sent two Responses API requests capped at 512 output tokens each. The read-only ledger verification matched the original USAJOBS run and confirmed both debits.

| Saved USAJOBS listing | Gemini result | GPT-6.1 Terra result |
| --- | --- | --- |
| Operations Research Analyst (Data Scientist) | Unavailable | Failed local evidence validation |
| Program Analyst (Data Science) | Unavailable | Supported fit with grounded Python and SQL citations |

The comparison is available through the OpenAI trial's `result` command. The browser continues to show the original saved run. The two-request OpenAI allowance is spent. No new requests went to USAJOBS, Adzuna, or Gemini.

### Approved Ashby Docker integration

- [x] Check the public Ashby company board. Its feed returned HTTP 200 without credentials, with 61 publicly listed jobs and plain-text descriptions for all 61. The decoded response was 2.64 MB, so the existing smaller job API limit is unsuitable for a full Ashby board response. [Ashby posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [x] Add a Docker-only Ashby board mode with Ashby's own company board as the demo default. Accept a configured board slug and company label, build the endpoint on Ashby's fixed API host, and make one manual read-only request with no retries and a bounded response. Search title and location locally so the board request carries no candidate data or search terms. The board endpoint needs no API key.
- [x] Normalize publicly listed rows using plain-text descriptions, published timestamps, and validated Ashby posting URLs. Deduplicate by canonical job URL, preserve remote and hybrid labels, and show listings and source status in the existing browser flow. Separate the Ashby receipt history from the spent USAJOBS and OpenAI trials. The first verification uses no model calls.
- [x] Test empty and malformed responses, oversized feeds, unlisted rows, duplicate URLs, unsafe destinations, keyword filtering, and manual dispatch limits. Build and test in Docker, then verify a public-board run and record the evidence.

The sample resume follows after the browser can display verified Ashby listings. Choose a role from the working feed and write a fictional resume for that role in the next step.

- [x] Create and verify the [fictional resume](../job-application-agent/code/output/pdf/ashby-demo-resume.pdf) for the Senior Product Engineer listing after browser verification.

All 280 tests passed with Hypothesis seed `5940` and the existing Starlette TestClient warning. The Docker Chrome run showed 25 listings and verified the Ashby posting link and job-details view. The saved run is partial because one listed row failed normalization. The ledger recorded one successful Ashby read and no model attempts. The one-read allowance is spent and the saved listings remain visible. The one-page resume was rendered and checked for text extraction.

### Approved Ashby Match Insights with GPT-6.1 Terra

- [x] Verify the current gap. The saved Ashby report contains board listings with `unevaluated` matches. The existing Terra runner reads only the USAJOBS archive and has no browser result overlay.
- [x] Reuse the Responses API adapter and the evidence validator for up to two saved Ashby listings, starting with Senior Product Engineer - Americas. Build a fixed fictional profile from the Jordan Park resume and allow only selected technical labels from the saved listing evidence. Keep the PDF, contact information, and raw posting descriptions local. Use a separate protected allowance and result bound to the Ashby run, resume version, model, and key.
- [x] Show the resulting Match Insights and their citations on the corresponding Ashby cards. The browser should read the separate protected result locally and preserve saved job decisions. Cards outside the trial continue to show the original job details. No board refresh or provider call on page load.
- [x] Verify mocked valid, unsupported, and failed responses, a different report or profile, stale receipts, and a third-attempt refusal. Verify the two relevant cards in Docker and Chrome before spending the allowance. With approval, run up to two paid Terra attempts with 512 output tokens each, no retries, and no new Ashby request.

#### Ashby Match Insights results

All 284 tests passed with Hypothesis seed `5940` and the existing Starlette TestClient warning. A separate Docker project exercised two mocked successful matches in Chrome. Both displayed resume and listing citations. An unevaluated card opened Job details. The browser app has read-only comparison access.

The live comparison used two paid Terra requests on the original saved Ashby run, one for Senior Product Engineer - Americas and one for Staff Product Engineer - Americas. Both returned output that failed local evidence checks. The browser shows an unavailable insight for each evaluated card. Diagnosis from retained logs ends at evidence validation. An offline evidence check found TypeScript, React, GraphQL, Node.js, and Redis terms in both postings and in the resume excerpts. Those overlaps are available locally for future validation work. They are not model-verified citations. The original 25 board cards and one original Ashby debit remain, and the separate two-request Terra allowance is spent.

#### Ashby insight correction

- [x] Preserve the failed Terra responses as failed in the protected report. Render exact local resume-to-listing citations for evaluated Ashby cards where Terra failed and local overlap exists. Label the evidence source in the browser.
- [x] Add allowlisted evidence-validation rule codes for future Terra failures. Verify the previous live cards and the offline regressions without additional provider requests.

All 285 tests passed with seed `5940` and the existing Starlette TestClient warning. In Chrome, both live Ashby cards displayed the local TypeScript, React, GraphQL, Node.js, and Redis citations. The persisted Terra report still shows both failed attempts and the original two debits. The board remained at one original request.

#### Approved Ashby search and insight coverage

- [x] Inspect the current saved board and allowance. The one-read Ashby allowance is spent. Two of 25 cards display insights. An offline check found exact resume-to-listing skill overlap on 18 cards, including all eight product-engineering cards.
- [x] Confirm that the [public job board documentation](https://developers.ashbyhq.com/docs/public-job-posting-api) publishes no quota. Remove the demo's count and enrollment-expiry limits for this board. Keep one request per manual confirmation, with no retries. Preserve the last successful results on a failed refresh, keep saved decisions, and recover after an interrupted search using the existing receipt-backed controls.
- [x] Compute local skill overlaps for every loaded or tracked Ashby card using the fictional resume. Show citations where evidence exists and an explicit no-overlap state elsewhere. Keep Terra as a separate optional trial and bind its displayed results to the exact evaluated snapshot.
- [x] Verify repeat searches, state across restart, HTTP 429 handling, and browser insight coverage. Confirm that the default workflow uses no model calls.

All 299 tests passed with seed `5940` and the existing Starlette TestClient warning. Tests cover an expired board enrollment, an interrupted search, an HTTP 429 followed by a fresh confirmation, saved jobs across filtered searches, and generated ledger histories. In Docker and Chrome, a product-engineering search returned eight cards with citations and a subsequent blank search returned 25 cards. After restarting the app, Chrome opened Match Insights for all 25 cards. Eighteen showed citations and seven showed no confirmed overlap. The board ledger recorded exactly two additional public reads. The original two Terra results remained readable in the separate archive.

For this demo change, the security review verified owner confirmation, a fixed board endpoint, and matching independent receipts. Resiliency checks verified preservation of the prior report on a failed refresh and recovery after interruption. Property-based testing exercised repeated ledger replay and single-search locking. Production deployment and recovery requirements are outside this demo change.

<a id="proposed-live-search-across-employers"></a>

#### Approved live search across employers

This U01 B6 follow-up expands the demo's US-18 live discovery path. The Ashby public endpoint returns postings for the configured employer. The eight Product Engineer results came from Ashby's own board. Ashby directs aggregators to partner feeds. Adzuna's search API queries a listing database across employers, and the project already has an Adzuna adapter and local key setup. [Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api) · [Ashby integration guidance](https://developers.ashbyhq.com/docs/integration-partners) · [Adzuna search API](https://developer.adzuna.com/docs/search)

- [x] Verify source coverage and review the existing Compose overlays. Document the expanded demo scope for approval.
- [x] Add Adzuna and Greenhouse alongside Ashby in the Docker demo's source selector. Route one request to Adzuna or to each configured Greenhouse board after confirmation. Reuse the Adzuna adapter and attribution, and keep the existing receipt histories. The Adzuna option mounts its two search credentials and requires a pinned request count. Greenhouse reads the public boards for River AI, Coefficient, Proton, and Ketryx by default. [Adzuna API terms](https://developer.adzuna.com/docs/terms_of_service) · [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html#list-jobs)
- [x] Apply the Jordan Park resume's local Match Insights to Adzuna and Greenhouse results. Keep posting links, employer names and source labels. Display the existing no-overlap state when the available text supports no shared terms. This path makes no model calls.
- [x] Verify source selection, request counts, rate-limit handling, duplicate listings, and local insights with fixtures. Run live Product Engineer searches in Docker and record the number of distinct employers and listings. Update the teammate runbook.

Once the search route and result contract are agreed, the local insight work can proceed alongside the source configuration and request handling. The live browser check depends on both and on an eligible Adzuna account.

Chrome verified 25 Greenhouse cards across Coefficient, Ketryx, Proton, and River AI after accepting the documented board's European posting URLs. Fifteen cards showed cited skill overlap. Adzuna returned 25 cards across four employers. Its results included manufacturing roles, and the returned excerpts produced no confirmed skill overlap. The eight prior Ashby cards remained available after rebuild. The Greenhouse search made four public requests and the Adzuna search made one credentialed request. No model calls were sent. All 300 tests passed with seed `5940` and the existing Starlette TestClient warning.

The change verifies source-bound confirmation, protected credentials and receipts, bounded requests, and validation of posting destinations. Tests cover preserving the previous report on rate limiting, duplicate suppression within a Greenhouse employer feed, exhaustion of the Adzuna evaluation allowance, and replay of repeated searches. Single-source and archived trial behavior remain covered by the existing suite.

#### Combined demo results

- [x] Review the existing review routes and source filter. The user requested a combined results view in the approved Docker demo. Each provider's latest report already supplies the listing, run, and evidence required to display it.
- [x] Make Discover show the latest results from all configured sources in one list. Keep per-source filtering, source attribution, original links, Match Insights, and Saved jobs. Label the existing search selector as the provider for the next manual refresh. Opening the list or changing its filter uses local reports and consumes no provider allowance.
- [x] Verify combined and filtered results in Chrome, preserve provider-scoped details and decisions, confirm that the offline sample flow still works, and document the combined view in the runbook.

Chrome showed 58 saved provider results together, with 25 Greenhouse, eight Ashby, and 25 Adzuna listings. The source filters and original listing detail routes worked for all three. A mocked save verified the correct provider route without changing saved jobs. The offline sample and return flow passed, with no live searches or changes in usage. All 300 repository tests passed.

- [x] Add a visible results source filter beside the dashboard search box. Default to All sources and keep it in sync with the filter dialog. Chrome verified all 58 results by default, all three source choices, and the filter on desktop and mobile. The filter made zero live searches. All 300 tests passed.

<a id="proposed-session-only-resume-profile"></a>

#### Approved session-only resume profile

This Docker demo follow-up extends US-01, US-02, and US-18. The demo currently exposes a fixed synthetic profile. The authenticated app session already survives a refresh via its session cookie. Signing in again starts a new session, and restarting the Docker app invalidates existing sessions. The full app's persistent profile store is outside this change.

- [x] Review the existing authentication, resume parser, and local Match Insights. The existing PDF and UTF-8 text parser can be reused without the full app's model-assisted extraction.
- [x] On **Resume and profile**, add **Sample profile**, **My resume**, and **Add resume**. Accept one text-based PDF or TXT file within the existing parser limits. Show the extracted evidence before activating the uploaded profile. Let the user switch between the two profiles and replace the uploaded resume.
- [x] Keep the uploaded profile, evidence, and active selection in app memory bound to the authenticated session. A refresh or another tab in the same session reads the current selection. Sign-out, expiry, a new sign-in, or restarting the app clears the uploaded profile and returns to the sample. Bind draft confirmation and profile changes to the current session.
- [x] Use the selected profile for local Match Insights on sample and live results, including already loaded jobs. Reuse the existing provider search flow. Resume text, evidence, and derived insights stay out of provider requests, durable job reports, Docker volumes, and logs. Existing public job results and saved job statuses remain available when a session resets.
- [x] Verify import validation, switching, refresh, logout, expiry, a fresh sign-in, and app restart. Test that an old session cannot retrieve or activate an upload and that changing profiles updates citations without a provider request. Exercise session transitions with generated test sequences and verify the flow in local Docker with a fictional resume.

The session controls and local evidence integration can proceed alongside the profile UI after the API contract is agreed. Docker verification depends on all three. The security extension applies to upload validation, session authorization, TLS, and keeping private data out of persistent stores and logs. The resiliency and property-based testing extensions apply to resets and stale requests.

All 303 tests passed with seed `5940`. Tests rejected invalid files, missing CSRF authorization, and stale drafts and sessions. The receipt-backed report retained the same public listing after personal matching, and the test profile excerpt was absent from the persisted ledger. Generated lifecycle sequences preserved the active session's state and cleared expired or revoked uploads. Chrome verified both file formats with fictional data, refresh and second-tab persistence, switching and cited evidence, sign-out, and restart. The browser made zero live searches. Persistent and production recovery checks do not apply to session-only resume data.

<a id="proposed-llm-feature-demonstration"></a>

#### Approved LLM feature demonstration

This Docker follow-up covers US-01, US-02, US-08, US-12, and US-18. The full app implements model-assisted claim extraction, grounded fit explanations, and reviewable bullet arrangement. Existing T1 fixtures cover the model-output validation path. The public-board demo currently uses local skill matching, and its earlier Ashby Terra attempts failed evidence validation. Those attempts remain historical observations. See the [T1 report](../build-and-test/t1-acceptance.md) and [Ashby comparison results](#ashby-match-insights-results).

- [x] Review the existing profile, fit, and bullet proposal flows and identify the fixtures and validation used by the full app.
- [x] Add a clearly labeled **Model replay** walkthrough using a fixed fictional resume and listing. Run the canned responses through the existing validators. Let the presenter confirm, correct, or reject proposed claims and inspect their source excerpts. Use the confirmed claims in subsequent steps.
- [x] Show a validated fit explanation in the replay with a resume citation, a listing citation, and an explicit gap or unknown. Include a reproducible rejected-output case that leaves the factual listing readable.
- [x] Let the presenter request a replayed bullet arrangement for the same job, inspect the original text, and accept or reject the order. Validate that the proposed IDs are unique, confirmed, and eligible. Keep the replay profile and decisions within the session.
- [x] Add an optional **Live model explanation** for one fictional case. Reuse the existing Docker model adapter, validation, and protected request accounting. Make one explicitly confirmed attempt per eligible allowance with no automatic retries. Label the actual provider and outcome. On failure, keep the listing and show the unavailable state. The replay stays available independently. A real provider test requires authorization to use the configured account for that attempt.
- [x] Verify the walkthrough in Docker with no provider credentials in replay mode. Test claim correction and rejection, both fit citations, invalid output, accept/reject of a bullet order, session cleanup, and the existing private-resume path. Update the runbook and the recording script with accurate labels for replay, local matching, and any successful live output.

The replay uses only repository-owned fictional inputs and synthetic responses. Uploaded resumes and their excerpts stay out of both replay inputs and live provider requests. The profile review and proposal screens can proceed alongside the fit screen after the replay case is fixed. End-to-end browser verification and recording depend on all three screens.

Chrome verified claim review and provenance, cited fit and unsupported output, bullet evidence and accept/reject, refresh, and reset on new sign-in. The browser made zero live requests. The optional Compose overlay passed configuration validation. Mocked OpenAI responses verified that the optional path sends only the fixed profile and listing, consumes at most one receipt-backed attempt, and rejects invalid citations. No actual OpenAI request was made. All 307 tests passed with seed `5940`. The runbook and Docker recording instructions cover the verified walkthrough.

Security checks cover session authorization, CSRF, fixed live inputs and one-request accounting. Resiliency checks cover invalid model output and a usable listing when the result is unavailable. Property-based tests cover conflicting updates and prior-session replay data. Private-data persistence and production recovery checks are outside this synthetic walkthrough.

<a id="proposed-full-app-docker-deployment"></a>

#### Approved full-app Docker deployment

The requested deliverable is the existing full application running under Compose. The restricted Docker app currently registers `Review` routes. The native launcher instantiates `Backend`, which supplies the full profile import and confirmation flow, scheduled and manual scans, fit explanations, saved decisions, bullet review, and optional SMTP. Its bootstrap currently requires macOS Keychain, three attested and independent encrypted volumes, and a separate Unix audit collector.

- [x] Identify native launcher dependencies and confirm that the full browser UI, API routes, scheduler, validators, and SQLite services already exist. Reuse these components in the Docker launcher.
- [x] Add a separate Compose deployment for the full app. Reuse the locked image build, run the existing `Backend` on localhost HTTPS, and use a separate unprivileged collector service with a restricted Unix socket. Verify sign-in, current origin and CSRF handling, and fail-closed behavior on collector loss. Initially publish port 8444 so the current demo stays available during verification. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)
- [x] Use the approved persistent encrypted storage scope. The host launcher verifies the three independent APFS mounts and creates fresh state directories. The app checks the attested bind mounts, and the collector uses a separate directory on the encrypted recovery volume. The default model mode uses synthetic responses against those stores and is labeled in the UI.
- [x] Allow explicit live configuration using mounted Compose secrets and the existing native model and search adapters. Keep a labeled credential-free replay option for verification, keep email off by default, and document which feature path is active. Provider tests use doubles unless a real run is separately authorized. [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [x] Verify the full profile and claim review, paste and search routes, grounded fit, accepted bullet order, saved decisions, delivery settings, and deletion through the browser. Test startup and shutdown, the collector boundary, and reopening persisted state. Update the teammate runbook and recording instructions to point to the full app.
- [x] Use host-attested encryption before enabling private writes. Preserve independent recovery and deletion checkpoint protections, protect secrets separately, validate the storage identity, and run encrypted backup, restore, and deletion drills. Start with fresh stores. Copying an existing native database is a separate migration task.

The persistent adapter uses the verified macOS APFS volumes already provisioned for the native app. Recovery uses snapshots generated from fresh Docker-specific state directories. The initial provider set is Adzuna and USAJOBS, matching the native app. Bringing over the restricted demo's Ashby and Greenhouse adapters is a separate full-app integration.

On Apple Silicon macOS, Chrome verified profile import and correction, sample and pasted search, cited fit, saved status, accepted bullet arrangement, delivery settings, CSRF, and deletion in the full app on port 8444. A stopped-app recovery drill restored the fictional profile, saved job, and accepted order into a fresh encrypted slot. With the collector stopped, an audited write failed and its previous saved status persisted. The same backup restored into another fresh slot after deleting the test profile, and the profile stayed deleted. The collector journal is on the encrypted recovery volume and runs under a distinct container UID. The browser showed a verified startup backup. No live provider or SMTP requests were sent. The live Compose configuration validated, and all 308 tests passed.

#### Live activation and proposed grouped resume review

- [x] Trace split bullets to line-oriented synthetic extraction and model excerpts that may cover only part of a paragraph. Ask the live extractor to return each complete wrapped bullet verbatim. Keep the existing original-text eligibility checks.
- [x] Enable the full app's live Docker configuration with manual searches during activation. This prevents an automatic startup scan from dispatching the already stored profile. Retain explicit live import and Live Search actions.
- [x] Verify live Gemini extraction and both existing job providers using fictional inputs. From the live Docker app container, one request per source returned three usable listings from Adzuna and three from USAJOBS. Gemini returned one validated claim and included both lines of the test's wrapped bullet. The stored profile stayed local during activation and the smoke test. All 308 tests passed.
- [x] Derive section and experience boundaries from source headings and layout where the source supports them. Fall back to grouping by source if a boundary is uncertain. Present each identifiable complete resume bullet as one review item, preserve its source excerpt, and keep neighboring bullets or headings separate.
- [x] Provide section and experience headings, an explicit group accept action for non-conflicting pending claims, and individual correction, rejection, and conflict resolution. Only choices confirmed by the user enter the active profile. Keep the previous confirmed profile available until the new draft is confirmed.
- [x] Verify wrapped PDF and TXT bullets, multiple experiences, unclear headings, conflicts across files, and original bullet eligibility. Review the grouped layout and a fresh import in the full Docker browser.

All 312 tests passed with seed `5940`, including wrapped PDF and TXT text, multiple experiences, source fallback, and original bullet eligibility. The synthetic Chrome test verified group acceptance, conflict exclusion, preservation of individual decisions, and draft discard. The first fictional live Gemini import failed output schema validation. After the prompt named the required JSON fields explicitly, the full Docker app accepted three claims, displayed two experience groups, and displayed the wrapped bullet as one item. The fictional draft was discarded without confirming a replacement. Docker remains in live mode with manual searches.

### Full Docker app switch to GPT-6.1 Terra

Use `gpt-6.1-terra` in the full app for resume extraction (US-01), search planning (US-04 and US-06), Match Insights (US-08), and resume bullet ordering (US-12). The restricted demo proved the model for fit using an adapter with a fixed fit schema. The full app needs that integration to accept the schema for each gateway task. The existing Docker OpenAI secret file is present.

- [x] Trace both Docker entry points and verify the OpenAI secret file exists without reading the credential.
- [x] Reuse the Responses API transport and parsing from `src/app/openai_trial.py` in the model gateway. Pass the appropriate schema and bounded output budget for each task. Keep the existing source, fit, and bullet validators. Preserve the restricted demo's receipt and allowance behavior.
- [x] Wire the OpenAI provider into `src/app/docker_full.py`, `docker/full/`, and `scripts/docker_full.py`. Mount the OpenAI key as a file secret, preserve Adzuna and USAJOBS, and allow an explicit switch back to Gemini. Keep local live activation on manual scans.
- [x] Test all four model tasks with mocked OpenAI responses, including invalid output and rate limits. Verify Compose startup and run a bounded live smoke test with repository-owned fictional data for extraction and fit. Record results and update the full-app runbook.

The gateway and Docker wiring can be developed in parallel after the provider interface is agreed. Activation depends on both and on the mocked checks. Security review covers credential mounts, redacted diagnostics, and validation. Resiliency review covers provider errors, timeouts, and rollback. Property coverage applies to schema and evidence validation. Storage and recovery design already exist for the full app.

The full app started healthy with OpenAI and manual scans. OpenAI and Gemini Compose configurations both validated. The live container mounted only the OpenAI model secret alongside the configured job-source secrets. Terra returned four validated fictional resume claims. The first fit response failed the exact shared-term check. After the prompt explicitly required a whole word or phrase shared by both cited texts, a single live retry produced two validated citations. These requests used only the fictional replay fixture. All 316 tests passed with seed `5940`, including mocked coverage of all four tasks, refusal, invalid output, rate limiting, redacted diagnostics, and the restricted trial's receipt limits. The existing recovery path had no changes. [OpenAI structured output guide](https://developers.openai.com/api/docs/guides/structured-outputs)

[Approval](docker-full-app-openai-questions.md)

### Accept all resume claims

- [x] Add a draft-wide **Accept all** action that shares the group acceptance rules. Select pending non-conflicting claims across all sources and preserve individual decisions. Keep **Confirm profile** as the save action.
- [x] Verify draft-wide acceptance and conflict handling in the existing browser journey. Rebuild the full live Docker app with manual scans and update the runbook.

Chrome verified selection across sources, preservation of corrections and rejections, exclusion of conflicts, and the separate confirmation step. All 316 tests passed. The rebuilt full app is healthy on port 8444 and serves the new control. Verification used fictional data and made zero model requests.

### Quick job summary

- [x] Add a **Quick summary** button to the job detail view (US-08). Display a short excerpt from the saved role description and an overall fit label from the existing assessment for the current profile. Keep citations and qualification details in **Match insights**.
- [x] Verify the summary alongside Match Insights in the browser. Cover supported, no-match, unavailable, and earlier-profile results. Rebuild the full Docker app with manual scans and update the runbook.

The summary is a local view of saved listing text and evidence. The fit label must never imply a current match without current cited evidence, and the role excerpt must stay within the display limit.

The Chrome journey verified the role excerpt and fit labels for supported, no-match, unavailable, and earlier-profile results. It also verified the excerpt limit and that Match Insights still shows the supporting evidence. All 316 tests passed. The full Docker app is healthy and serves the new button with GPT-6.1 Terra and manual scans.
