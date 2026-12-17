# Step 8 · Synthetic replay evidence

> **Current status.** [All 49 acceptance results](t1-acceptance.md) are recorded. This report preserves the original ten-case evaluation, including the six initial blocks and the subsequent confirmations.

**December 15, 2026 · Automated run as described on `main`**

Alyssa Cohen (ac2726) drove this session on December 15, 2026 ET. Automated observations only. At the time of this run, independent review and formal T1 approval were open. See the [subsequent confirmation](#acceptance-update). Base revision `39aa331` plus the local test changes. macOS arm64, uv 0.13.16, Python 3.12.16, locked dependencies. The scan clock is December 14, 2026 at 12:00 UTC. The separate Chrome preview uses its own synthetic jobs and clock.

**December 15–16, 2026 · Evaluation as described on `alyssa/p3-fixtures`**

Alyssa Cohen (ac2726) completed automated synthetic evaluation on December 15, 2026 ET and manual Chrome verification in the synthetic preview with the replay stub on December 16, 2026 ET. Independent review and formal T1 approval remain open. The automated run used base revision `39aa331` plus the test changes subsequently committed as `994d65a`. macOS arm64, uv 0.13.16, Python 3.12.16, locked dependencies. The scan clock is December 14, 2026 at 12:00 UTC. The separate Chrome preview uses its own synthetic jobs and clock.

[Expected outcomes v1](../../../tests/fixtures/t1-v1.json) (SHA-256 prefix `abc69da20e2a`) pair with [received listings](../../../tests/fixtures/listings.json). P-01 covers internship and adversarial cases. P-02 covers graduate fit and arrangement review. The [integration replay](../../../tests/integration/test_fixture_journey.py) uses real validation and disposable storage with synthetic model, HTTP and mail dependencies. No live AI, provider or email evidence. The [P4 checklist](../../inception/plans/p4-acceptance-checklist.md) remains the team acceptance record.

## Acceptance update

On December 16, 2026, [Yiyang Cheng (yc3259)](https://github.com/spectre729/info-5940-final/pull/24#pullrequestreview-6365527544) confirmed that all six criteria left open in the original run passed. The table records the source of each result. The confirmation did not supply separate screen captures, model transcripts or a machine log. The original run below retains its six blocked observations.

**December 16, 2026 · PR #24 acceptance update on `main` with Yiyang Cheng’s confirmations**

| Criterion | Current result | Evidence |
|---|---|---|
| US-08.1 | Pass | Yiyang confirmed the in-app model explanation and its grounding. |
| US-08.2 | Pass | Yiyang confirmed the unsupported evidence and injection cases. |
| US-08.3 | Pass | Alyssa’s replay showed an empty shortlist for the accounting role. |
| US-09.1 | Pass | Yiyang confirmed saved and hidden status across repeat scans and restart. |
| US-09.2 | Pass | Alyssa’s replay collapsed four inputs to two persistent listings. |
| US-09.3 | Pass | Alyssa’s detail-read test and replay distinguished viewing from explicit decisions. |
| US-12.1 | Pass | Yiyang confirmed the displayed original bullets and provenance. |
| US-12.2 | Pass | Alyssa’s replay rejected invented, repeated and withdrawn IDs. |
| US-12.3 | Pass | Yiyang confirmed acceptance and rejection behavior. |
| US-18.1 | Pass | Yiyang confirmed the independent fresh-laptop synthetic replay. |

[PR #24](https://github.com/spectre729/info-5940-final/pull/24) merged as `84e9ed4`. [CI on `994d65a`](https://github.com/spectre729/info-5940-final/actions/runs/49725276207) passed the synthetic tests and dependency audit. The six confirmations are separate from CI. This closes ten items on the [P4 checklist](../../inception/plans/p4-acceptance-checklist.md). Don coordinates formal team approval.

## Results for this run

**December 15, 2026 · Alyssa Cohen’s original automated evaluation preserved on `main`**

| Criterion | Case and evidence | Observation | Status |
|---|---|---|---|
| US-08.1 | P-02, corrected replay | v2 sent “Built a Python dashboard for transit.” Claim python retained source-span from “Built a Python dashboard.” On synthetic-1 the detail was “Python dashboard work. Clearance required.” Clearance was unconfirmed and work authorization unknown. | Blocked for actual in-app model evidence |
| US-08.2 | P-01, injected listing synthetic-2 | Invented ID, absent detail 9 and injected Terraform overlap each returned unavailable with zero citations and zero recommendations. | Blocked for comparison of these three screens |
| US-08.3 | P-02, synthetic-3 | One factual accounting card, no match, zero shortlisted. | Pass |
| US-09.1 | Both, two identities | synthetic-1 saved and the no-ID intern hidden. Both decisions survived reversed replay and storage reopen with no new recommendations. | Blocked for paired manual review |
| US-09.2 | Both, two identities | Analyst title changed under synthetic-1. Example Library, Data intern, New York and https://example.test/intern matched after case, space and trailing slash normalization. Four inputs yielded two cards on each replay, retaining both statuses. | Pass |
| US-09.3 | Both, [detail read](../../../tests/integration/test_browser_journey.py) and two identities | Opening details and refreshing left revision zero and no status or tracked role. Explicit applied and rejected survived on separate roles. | Pass |
| US-12.1 | P-02, reporting | Preview returned dashboard then queries once each, matching the complete confirmed objects from text:1:resume (“Built a dashboard.” and “Wrote SQL queries.”). | Blocked for manual display and provenance comparison |
| US-12.2 | P-01, invalid orders | Invented ID, repeated queries and withdrawn v2 ID absent in v3 each failed validation. The v3 originals and previous queries order remained intact. | Pass |
| US-12.3 | P-02, reporting | v1 had no saved order. Rejection and reopen left none. Fresh acceptance persisted dashboard then queries. Both reopens retained the original profile. | Blocked for manual review of the same case |
| US-18.1 | Both, replay and [partial scan](../../../tests/integration/test_scan.py) | 72 hours fresh, one second older stale by age, date-only and future unknown. Mock 503 preserved stale evidence and partial results. Corrections, duplicates, unknowns and rejection covered above. | Blocked for independent fresh-laptop run |

## Manual Chrome verification · December 16, 2026

Alyssa Cohen (ac2726) used Chrome on macOS from approximately 12:35 to 12:47 AM ET. Every manual observation below comes from the [synthetic preview](../../../tests/integration/browser_preview.py) with the replay stub. None provides live-model evidence. The banner read “Synthetic preview · Sample data only · No live AI or email.”

### US-08.1 · Synthetic preview with replay stub

On Growth Analyst (Bloom Studio), Alyssa opened both SQL and Tableau citations. Each View source link displayed original resume text identical to the claim. Listing evidence displayed the received description.

> Explore user engagement with SQL and Tableau. Share weekly insights with our growth team.

Things to verify displayed “Work authorization - unknown” with an information icon. The listing contained no eligibility statement. The stub returns an empty gaps list and a fixed work authorization unknown. The automated fixture separately exercises an unconfirmed clearance requirement.

### US-09.1 · Synthetic preview with replay stub

Product Data Analyst (Orbit Labs) left Recommended and appeared under Saved jobs marked Saved. After Cmd + R, the session remained signed in and the saved status persisted. Set status offered Saved, Applied, Hidden and Rejected.

Business Intelligence Analyst (Cascade) left Recommended after being hidden and remained visible under All jobs with the Hidden label. Recommended decreased from six to three across the session. Alyssa also saved Growth Analyst by accident, so hiding alone does not explain the decrease.

A paired manual comparison after repeat scanning and restart remains outstanding. The automated replay separately covers repeated listings and storage reopen.

### US-12.1 · Synthetic preview with replay stub

The Resume bullets tab displayed “Review the order of your original, confirmed bullets. Your profile stays unchanged.”

Preview arrangement displayed Tableau, SQL and Python once each. Every View source link displayed identical original text from Text source 1. The stub reverses the confirmed profile order. Automated tests separately verify ID membership and uniqueness.

### US-12.3 · Synthetic preview with replay stub

Rejecting the proposal returned the tab to Preview arrangement with no saved order. The Profile tab retained the original Python, SQL, Tableau order, confirmed text and sources.

Accepting a fresh proposal displayed Saved order in Tableau, SQL, Python order with original text and View source links. After Cmd + R and reopening Growth Analyst, the saved order remained unchanged. Automated tests separately verify profile version, stored IDs and storage reopen.

### Limits of the synthetic preview with replay stub

Alyssa did not observe a gap case, US-08.2 invalid or unavailable explanation screens, or a US-18.1 fresh-laptop run. The US-18.2 color-only check was outside this session.

### Additional manual observations · Synthetic preview with replay stub

- **US-09.2** — On a fresh scan, All jobs showed 7 and Recommended showed 6. Product Data Analyst appeared once.
- **US-09.3** — Opening Match insights, Job details and Resume bullets on an untouched job left Set status unchanged.
- **US-18.2** — Pressing Tab moved focus through page controls, with a visible outline on View source and Listing evidence, then into Chrome’s own controls. This partial keyboard observation does not establish full accessibility or change the score.

## Combined automated and manual results

Six criteria passed and four remain blocked in Alyssa’s evaluation. The automated replay and manual synthetic preview use separate datasets. All manual results use the replay stub and provide no live-model evidence. Independent review and formal team acceptance remain open.

**December 16, 2026 · Alyssa Cohen’s combined evaluation on `alyssa/p3-fixtures`**

| Criterion | Case and evidence | Observation | Status |
|---|---|---|---|
| US-08.1 | P-02, corrected replay and synthetic preview with replay stub | Automated v2 retained source-span for the corrected Python claim and distinguished unconfirmed clearance from unknown authorization. Growth Analyst SQL and Tableau citations matched original resume and listing text. Work authorization displayed as unknown. | Blocked for actual in-app model evidence and manual gap display |
| US-08.2 | P-01, injected listing synthetic-2 | Invented ID, absent detail 9 and injected Terraform overlap each returned unavailable with zero citations and zero recommendations. | Blocked for comparison of these three screens |
| US-08.3 | P-02, synthetic-3 | One factual accounting card, no match, zero shortlisted. | Pass |
| US-09.1 | Both, two identities and synthetic preview with replay stub | Automated saved and hidden decisions survived reversed replay and storage reopen without new recommendations. The preview confirmed both labels, removal from Recommended and saved persistence after refresh. | Blocked for paired manual repeat-scan and restart verification |
| US-09.2 | Both, two identities and synthetic preview with replay stub | Fresh preview scan showed 7 All jobs, 6 Recommended and one Product Data Analyst. In automated replay, the analyst title changed under synthetic-1. Example Library, Data intern, New York and https://example.test/intern matched after case, space and trailing slash normalization. Four inputs yielded two cards on each replay, retaining both statuses. | Pass |
| US-09.3 | Both, [detail read](../../../tests/integration/test_browser_journey.py) and synthetic preview with replay stub | Viewing all three tabs left Set status unchanged in the preview. In automated checks, opening details and refreshing left revision zero and no status or tracked role. Explicit applied and rejected survived on separate roles. | Pass |
| US-12.1 | P-02, reporting replay and synthetic preview with replay stub | Automated preview returned dashboard then queries once each, matching complete confirmed objects. The proposed Tableau, SQL, Python order is the stub’s reversal of the profile order. The manual Pass covers display, original wording and Text source 1 provenance only. Relevance ranking was not evaluated. | Pass |
| US-12.2 | P-01, invalid orders | Invented ID, repeated queries and withdrawn v2 ID absent in v3 each failed validation. The v3 originals and previous queries order remained intact. | Pass |
| US-12.3 | P-02, reporting replay and synthetic preview with replay stub | Automated v1 rejection preserved the profile and empty arrangement. Acceptance persisted dashboard then queries across storage reopen. In the preview, rejection preserved original claims and order. Explicit acceptance saved Tableau, SQL, Python and retained that order after refresh. | Pass |
| US-18.1 | Both, synthetic preview with replay stub and [partial scan](../../../tests/integration/test_scan.py) | Automated replay showed 72 hours fresh, one second older stale by age, date-only and future unknown. Mock 503 preserved stale evidence and partial results. The preview confirmed synthetic labeling and bullet rejection. Corrections, duplicates and unknowns covered above. | Blocked for independent fresh-laptop run |

## Reproduction and reruns

Run from the repository root with Python 3.12 and uv. No provider credentials are needed.

```sh
uv sync --locked
uv run --locked python -m pytest -q tests/integration/test_fixture_journey.py tests/property/test_saved_state.py tests/integration/test_browser_journey.py tests/integration/test_scan.py
uv run --locked python -m pytest -q
```

The initial ten integration cases passed. First full run had 291 passes and five failures. Four collector socket tests were denied by the sandbox. The [generated state test](../../../tests/property/test_saved_state.py) expected None for untouched listings. Seed 2726 minimized to saving the intern once. The store reports not_found for the untouched graduate listing. Corrected that assertion, added the HTTP detail read and reran with local socket access. All 297 passed with one Starlette TestClient deprecation warning. The property checks 30 sequences of up to eight writes with reopens.

Security checks used disposable synthetic inputs and rejected invented evidence. Resiliency checks included partial provider failure and storage reopen. Generated checks covered status isolation and revisions. Deployment, real recovery and live reliability were outside this run.

With Chrome and Playwright 1.66.0 available to Node, run `node tests/integration/browser_journey.cjs`. The [browser journey](../../../tests/integration/browser_journey.cjs) initially timed out with an open dialog intercepting clicks in Settings. After waiting for the mobile scan details dialog to open before Escape, the rerun passed, including 448 generated posting cases and one intercepted navigation. The console also logged three HTTP 401 responses. The synthetic preview identified sample data and disabled live AI and email. Chrome exercised bullet rejection, acceptance, saved order and Applied after reload on separate preview data.

## Second manual Chrome session · December 16, 2026

Alyssa Cohen (ac2726) used Chrome on macOS from approximately 6:08 to 6:21 AM ET. Every observation in this section comes from the synthetic browser preview with the replay stub. No live model, source or email calls were made. These observations provide no live-model evidence and leave criterion statuses and team review unchanged.

### US-02 · Profile review and matching after rejection

Profile → Edit profile showed View source and a choice of Defer, Accept, Correct or Reject for each claim. The page said only accepted and corrected claims are confirmed and that rejected and deferred claims stay out of matching.

After Alyssa rejected Tableau and confirmed, the banner read “Profile confirmed. Only your confirmed claims are used for matching.” Discover showed two confirmed claims and cleared the prior scan. After another Sample Search, Product Data Analyst cited only Python and SQL. Tableau was absent. Preview arrangement showed SQL followed by Python with original text and matching sources. The replay stub reversed the profile order.

Profile listed two confirmed claims. Edit profile no longer offered the rejected Tableau claim for re-acceptance. Re-import would be needed to review it again through this flow. Discard draft left both confirmed claims unchanged.

### US-07 · Freshness labels

The list displayed Fresh for postings aged 2h, 5h, 9h and 1d. Older and Age unknown also appeared as text.

### US-05 and US-08.1 · Pasted listing

Add a job offered an optional title, a description and an optional source URL. The form said only pasted text is evaluated, links are never fetched, the scan replaces current results and tracked jobs remain available. Alyssa pasted the following text.

> Entry-level analyst role. Requires SQL and Python. Applicants must hold an active security clearance.

One card appeared with Location unknown, Age unknown, a “Simulated recommendations” banner and cited Python and SQL matches. Job details reproduced the text verbatim. Source ID was not supplied. Posted, Deadline, Work arrangement and Eligibility were unknown. Fetched showed a time.

Match insights omitted clearance. Things to verify listed only work authorization and work arrangement as unknown. The [replay stub](../../../tests/integration/browser_preview.py#L61) always supplies an empty gaps list. This result is consistent with the stub and does not establish a display defect. US-08.1 remains Blocked.

The pasted job disappeared after another Sample Search, consistent with the form’s notice. Saved jobs appeared only after a job was saved.

### US-10, US-11, US-17 and US-15 · Settings and scan details

Delivery stated that results always appear in the app and fixture replays never send email. Email my results was unchecked by default and remained off. The page said “Email relay unavailable. In-app delivery stays on.”

Developer Settings showed no configured live sources, Last successful live scan Never, Fixture replay Available, Model Synthetic responses and Scheduler Inactive. Recovery showed backup and restore status Unavailable and warned that no backup evidence was reported. Scan details showed Last search Succeeded, Fixture Completed with a last success time and 0 skipped, and Email Not attempted.

### Limits of this synthetic replay session

Alyssa did not observe a populated gap in Chrome, US-08.2 invalid-explanation screens, partial source failure, scheduler execution or four-hour catch-up, email delivery, restart persistence, recovery or a fresh-laptop run. Partial source failure has automated coverage only.

## US-08.1 · One live Gemini fit at the service level

Alyssa Cohen (ac2726) reported one request to Google Gemini `gemini-3.8-flash` using her own free key. Retries were disabled. The run used only the corrected synthetic P-02 profile `v2` (“Built a Python dashboard for transit.”) and listing `synthetic-1`. It skipped resume extraction, external job sources and email. The exact build revision for the run was not reported.

| Service result | Observed value |
|---|---|
| Status | `supported` |
| Citation count | 1 |
| Claim and evidence | `python` and `source-span` |
| Listing text | Python dashboard work. Clearance required. |
| Matched phrase | Python dashboard |
| Unconfirmed | `["Python dashboard work. Clearance required."]` |
| Unknowns | `["work authorization", "clearance"]` |

The live fit produced a populated gap. The [synthetic preview stub](../../../tests/integration/browser_preview.py#L61) always returns an empty gaps list. The gap wording was coarse. The service returned the entire listing detail, including the supported Python phrase, and also listed clearance under unknowns. The result does not establish that the candidate lacks clearance.

This single service result provides no browser display or repeatability evidence. Verification of a populated gap alongside uncertainty in the browser and formal T1 acceptance remain open. No criterion status or team approval changed.
