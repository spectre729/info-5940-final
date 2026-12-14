# U01 functional design review

U01 covers US-01 through US-18. Don closed the functional review on December 13. The selected interactions are listed below; the [review plan](../../plans/job-application-agent-functional-design-plan.md) preserves alternatives and feedback.

| Action | App behavior | Observable outcome |
|---|---|---|
| Import and confirm (US-01–03) | Create source-linked draft claims from text-bearing resumes or pasted text. Collect corrections and exclusions. Commit a confirmed snapshot only against the expected version. | The next scan sees the corrected version. Older explanations display their original version or are invalidated. An unreadable file offers a paste path. |
| Discover (US-04–07) | Use the confirmed snapshot to request allowlisted searches. Validate model tool intents before dispatch. Accept user-pasted text with optional attribution and labeled fixture replay. | A listing retains the text actually returned, source, link, fetch time and independently verified posting time. |
| Explain and decide (US-08–10) | Compare received listing evidence to confirmed claims. Validate references, classify missing facts, then display supported matches. Save or hide only on an explicit action. | Both citations are inspectable. An empty shortlist is valid. Repeated listings retain the student's decision. |
| Deliver (US-11) | Persist the in-app result first. Check current recipient and opt-in before any email attempt. | Failed or uncertain email delivery has its own status. The same results remain readable locally. |
| Arrange bullets (US-12) | Propose existing confirmed bullet IDs for a selected job and profile version. Show original text. Validate again when accepted. | Accept saves the job-specific order. Reject leaves both canonical profile and previously saved arrangement intact. |
| Protect and recover (US-13–18) | Authorize reads and mutations, record redacted events, support deletion, backup and restore, and distinguish replay from live data. | An authorized reviewer can inspect and delete data, see last successful scan/backup and run the demo using synthetic inputs. |

## Scan lifecycle

Manual, scheduled and startup triggers use the same active-run check. Return the active scan receipt to concurrent callers. Otherwise persist a pending run with the current profile version, move it to running, and record outcomes by source. Keep usable batches when another source fails. Report complete, partial or failed results according to actual outcomes. On restart mark unfinished runs interrupted, show saved results and issue at most one due catch-up. Release the active-run lock on every terminal path.

## Reviewed functional decisions

1. Show two source excerpts side by side. Compatible descriptions may coexist with their sources. Require the student to resolve contradictory facts before use. Retain original bullet wording for job-specific selection.
2. MVP tie-break: within equal freshness and fit priority, sort verified posting times newest first, unknown dates last, then stable listing ID. Dennis proposed prioritizing a verified closing deadline instead. Preserve a source deadline when supplied. Never infer one from a posting date. Use a distinct tie-break test for known dates, missing dates and equal timestamps.
3. Keep usable jobs visible, show a concise partial-results notice and reveal per-source details on demand. Preserve stale labels and the last successful results.

## Handoff to code planning

Dennis owns shared IDs, persistence and recovery boundaries, and B3 delivery. Yiyang Cheng (yc3259) owns B4 retrieval, scheduling, freshness, deduplication and saved decisions. Yiyang also leads B2 confirmed profiles and the model gateway, with Dennis reviewing its interfaces. Alyssa leads B4 fit explanations and evidence review and B6 review screens. Don Seo built the original B5 service in [PR #17](https://github.com/spectre729/info-5940-final/pull/17). Yiyang Cheng (yc3259) took over B5 completion, integration and US-12 verification. Yiyang maps the P4 checklist to acceptance checks. Don coordinates review and records real decisions. Follow B1–B6 in the team handoff. After Functional Design approval, complete NFR Requirements, NFR Design and local Infrastructure Design, then review the U01 code plan before implementation.
