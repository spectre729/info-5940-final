# U01 rules and acceptance examples

Functional Design baseline, December 13. Use the team's P4 checklist for the full acceptance run.

| Rule | Example and expected result |
|---|---|
| Confirmation and provenance | For a corrected Python claim and rejected SQL claim, only the confirmed correction may support a match. An abandoned draft cannot replace the confirmed snapshot. A stale confirmation returns a conflict and prompts review. |
| Scheduling | While the server runs, scan every four hours or on demand. On startup, no prior success or age greater than four hours triggers one scan. Exactly four hours since success does not trigger startup catch-up. A closed app sends no email and performs no scan. |
| Freshness | With a fixed aware clock, a verified posting aged 72 hours is fresh; 72 hours plus one second is older. A future, conflicting or insufficiently precise time is unknown. Fetch time cannot establish posting age. |
| Listing identity | Prefer the source/requisition identity, then the approved normalized employer/title/location/URL fallback. A duplicate cannot reset a hidden or saved status. Viewing never implies application. |
| Grounding | Require at least one confirmed claim and one received listing detail per explanation. Reject invalid references. If the profile is silent on clearance, say it is unconfirmed. Keep factual listings visible when interpretation fails. |
| Partial runs | A failed source keeps its old success watermark. Display available jobs and distinguish stale results, provider failure and a successful scan with no matches. |
| Delivery | Default to in-app only. Recheck explicit consent and validated recipient before sending. Uncertain SMTP outcomes remain uncertain; retries must avoid duplicate notification. |
| Bullet arrangement | IDs must be unique and belong to the selected confirmed version. Render original wording. Reject stale proposals or invalid IDs without changing a saved arrangement. |
| Recovery and deletion | Check authorization and version on private mutations. Record the deletion generation. Restore verifies integrity, keys and deletion state before making recovered data visible. Verify the four-hour recovery and 24-hour data-loss targets in Build and Test. |

Property checks should exercise repeated save/refresh/restart sequences, freshness boundaries, confirmed-profile round trips and valid bullet subsets. Preserve real test results for T1.
