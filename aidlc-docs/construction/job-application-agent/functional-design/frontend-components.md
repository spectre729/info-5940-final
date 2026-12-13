# U01 screens and interactions

Functional Design baseline, December 13. The screen names describe behavior; route names below are specified only where already approved.

| Screen | Data and controls | Error, empty and stale behavior |
|---|---|---|
| Profile import and review | File/text inputs, claim cards, original excerpts, correction, reject and confirm controls. Bind edits to the draft and expected version. | Offer paste for scan-only input. Mark contradictions unresolved. On a version conflict, reload current evidence before accepting another edit. |
| Shortlist and scan status | Show saved results on launch. Scan now uses POST /api/scans, then reads GET /api/scans/{id}. Display source, freshness, fit, gaps, status and original listing link. | Join an active run. Distinguish no matches, partial results, unavailable explanations, interrupted runs and stale saved results using text. |
| Job detail and bullet review | Open both explanation citations. Save/hide the listing. Show a proposed order using original bullets; accept or reject explicitly. | Unknown eligibility stays visible. A stale profile version requires a fresh proposal before acceptance. |
| Delivery preferences | In-app default. User enters and validates a recipient before opting into email. Show latest delivery outcome separately from scan status. | Invalid recipient prevents opt-in. Failed delivery leaves in-app results available. |
| Data and recovery | Authorized source inspection, deletion confirmation, last successful backup and restore status. | Clearly explain deletion effects and recovery limits. A failed integrity check leaves the current data protected and reports failure. |

Use labeled keyboard-operable controls, visible focus, readable validation and text status independent of color. After an async run, announce the updated status without moving the user away from the current job. Label synthetic replay, live retrieval and the actual model call separately during the demo.
