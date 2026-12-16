# Step 8 · Synthetic replay evidence

Alyssa Cohen (ac2726) drove this session on December 15, 2026 ET. Automated observations only. Independent review and formal T1 approval remain open. Base revision `39aa331` plus the local test changes. macOS arm64, uv 0.13.16, Python 3.12.16, locked dependencies. The scan clock is December 14, 2026 at 12:00 UTC. The separate Chrome preview uses its own synthetic jobs and clock.

[Expected outcomes v1](../../../tests/fixtures/t1-v1.json) (SHA-256 prefix `abc69da20e2a`) pair with [received listings](../../../tests/fixtures/listings.json). P-01 covers internship and adversarial cases. P-02 covers graduate fit and arrangement review. The [integration replay](../../../tests/integration/test_fixture_journey.py) uses real validation and disposable storage with synthetic model, HTTP and mail dependencies. No live AI, provider or email evidence. The [P4 checklist](../../inception/plans/p4-acceptance-checklist.md) remains the team acceptance record.

## Results for this run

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
