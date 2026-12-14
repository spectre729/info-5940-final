# P3 synthetic evaluation

From the repository root, run:

```sh
uv sync --locked --python 3.12
uv run --locked pytest -q tests/integration/test_p3_discovery.py tests/integration/test_b5_profile_handoff.py
```

The P3 runner feeds a synthetic resume and pasted text through B2 review, then runs the real B4 coordinator, ranking, decisions and SQLite persistence. Source HTTP and provider output are scripted. These tests measure how the app handles known evidence; they do not measure live model accuracy. No credentials are required.

## Expected outcomes for the B4 reviewer

Use the independent answer key in `p3_discovery.json`. The reference clock is December 14 at 12:00 UTC.

| Scenario | What to inspect |
| --- | --- |
| Profile correction | Only the corrected Python testing claim is sent for matching. Its citation retains the original resume excerpt. The rejected SQL and deferred Rust claims are absent. |
| Ranking and relevance | Of six input rows, five distinct factual cards remain. Four qualify for the shortlist: latest, edge, late, undated. The SQL/Rust role remains factual with no match. |
| Posting age | An exact 72-hour age is fresh, 72 hours plus one second is older, and a missing posting date is unknown despite a known fetch time. |
| Citation and eligibility | Every recommended card cites the confirmed claim, original evidence ID and exact listing detail. Clearance remains unconfirmed; work authorization and work arrangement stay unknown. |
| Repeat scan | Save edge, scan the same six rows again, and expect one saved edge card with its original ID and revision. The remaining shortlist contains latest, late and undated. |
| Source outage | After both simulated sources succeed, advance five hours and return HTTP 503 for Adzuna. Expect a partial scan, the old Adzuna success time and stale evidence, and a new USAJOBS success time. |
| Invalid model citation | Return an invented claim ID for both simulated source results. Expect a partial scan with both factual listings accessible, no supported recommendation, and explanation unavailable. |

For additional future/date-only timestamps and provider retry checks, run the existing B4 suite in `tests/integration/test_scan.py` and `tests/property/test_freshness.py`. For B5 use the separate `bullet_arrangement.json` answer key. When the integrated app is available, record the build, actual provider/model, profile version and selected listing alongside the observed citations. Keep that live result separate from the synthetic replay.
