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

## B6 destination rules

Approved for [posting access](frontend-components.md#b6-posting-access). Apply in order.

1. Use the selected observation’s provenance and stored posting URL. Fixture records remain local in every environment. The isolated preview permits no external posting actions. A URL in body text, model output or a sample cannot override either rule.
2. Use the original Adzuna HTTP or HTTPS redirect for display, navigation and copying, including public application IDs and attribution parameters. Never substitute a normalized URL. Require an absolute web destination without embedded credentials or API secrets. Withhold executable links. A blocked destination leaves safe job details available. The existing HTTPS-only action rule continues for pasted and USAJOBS destinations.
3. Display the parsed initial hostname. Classify branded domains by exact host or a dot-delimited subdomain. Preserve functional query parameters, encoding and fragments in the link. The deduplication key can normalize URLs and must never supply the navigation target. Do not synthesize a link from a title, source ID, employer or model response.
4. Keep external navigation user-initiated with `target="_blank"` and `rel="noopener noreferrer"`. Do not prefetch, follow redirects in the backend, scrape, submit forms, append private data, or log full URLs or clipboard contents. Retain existing CSP, origin, session and CSRF controls.
5. Opening, copying and copy failure leave the listing decision, revision, profile and bullet arrangement unchanged. A later explicit status change uses the existing authorized write and expected revision. If the profile is stale, preserve factual evidence without enabling outdated fit or bullet actions.

## Live review limits

Pending local approval for Option B. This restriction applies only to the isolated Windows demo. FR-04 and US-06 still require the regular product's scheduled behavior. The live review cannot establish scheduled-scan acceptance.

| Permitted operation | Maximum attempts | Permitted trigger |
|---|---:|---|
| Adzuna US search | 1 | Explicitly confirmed live run |
| USAJOBS search | 1 | Same run |
| Gemini fit for an Adzuna listing | 1 | Valid distinct candidate from that source |
| Gemini fit for a USAJOBS listing | 1 | Valid distinct candidate from that source |

The total is four attempts across all sessions and restarts. The reported Gemini allowance of 25 is context only. No borrowing, retries, second pages, probes, redirects, SDK fallback, paid use or additional calls. Reserve each slot durably immediately before dispatch. Failed, timed-out and uncertain dispatches consume their slots. Skipped work makes no request. A completed or interrupted run locks further use, even with slots left. Only fresh explicit authorization from Yiyang can change these limits.

The only permitted external API traffic is the table above. Startup, catch-up, confirmation of profile claims, fixture replay, background tasks, manual status writes, health reads, reloads and opening the local report spend zero. Browser navigation to an original posting is a separate user action. Never dereference that URL on the server. Reject credential-bearing destinations and never expose provider request URLs.

## Discover mode rules

The [academic amendment](../infrastructure-design/academic-demo-amendment.md) supersedes the original allocation above. Both Adzuna and Gemini have used two attempts. USAJOBS remains disabled for the Windows demonstration. Search mode, refresh and sample status changes cannot allocate a slot.

Search terms must be bounded, with no control characters, credentials or arbitrary destination fields. Optional location is sent separately. A submitted custom live search cannot join a different active search. Only a confirmed profile participates. Sample jobs and matches remain local and never imply an AI call. Changing search terms does not modify profile claims, preferences, saved status or bullet decisions.
