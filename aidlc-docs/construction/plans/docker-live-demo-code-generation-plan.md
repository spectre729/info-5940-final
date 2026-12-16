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
