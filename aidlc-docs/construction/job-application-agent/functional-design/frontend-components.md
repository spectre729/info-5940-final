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

## B6 posting access

**[Approved by Yiyang](../../plans/b6-posting-design-questions.md#question-1) on December 14, 2026.** This amendment preserves the December 13 baseline above and replaces the original link at the end of Job details with persistent header actions.

### From a match to an application

In Discover and Saved jobs, show the source on each card. Keep the selected job's primary action, **Copy link** when available, Save and Set status in the header above Match insights, Job details and Resume bullets. A student can check the posting before preparing bullets or open it afterward. No recommendation, save or bullet acceptance is required to inspect a source.

Place the source, initial destination hostname, posting age and any supplied closing date near the title. Identify stale results and unknown dates in text. Disclose redirects where relevant. Never describe a link as a verified employer application or an opening as still available based on its URL. Job details retains the received text, source ID, timestamps and evidence even if navigation or model output fails.

| Selected job | Primary action and visible destination | Copy link |
|---|---|---|
| Adzuna with a usable URL | **View original posting** · Show the full selectable HTTP or HTTPS redirect, initial host and new-tab cue. Preserve tracking fields, app ID, escaping, parameter order and fragment. Label received text **Adzuna snippet**. | Copy the supplied redirect URL. |
| USAJOBS with a usable URL | **View on USAJOBS** for a USAJOBS host. Otherwise use **View original posting** with the actual host. Label the received text **Qualification summary**. | Copy the supplied position URL. |
| Pasted text with a usable URL | **Open supplied link** · user-provided, hostname and new-tab cue. A LinkedIn label requires the actual LinkedIn domain or its subdomain. | Copy only the user-supplied link. |
| Missing, invalid or unsupported URL | **View saved description** opens the received evidence locally. Explain why no external link is offered. | Omit. |
| Fixture, including a fixture with a URL | **View sample posting** opens a local synthetic view. Show **Sample job · No live application**. | Omit. |
| User paste inside the isolated preview | **View saved description** with **Preview · External links unavailable**. Keep user text distinct from fictional listings. | Omit. |

Fixture provenance and preview restrictions take precedence over any URL. A model configuration alone does not establish posting provenance. The sample view uses a named, keyboard-accessible local dialog with the fictional employer, supplied description, requirements when present, and illustrative next steps. It has no submission form, external destination or application claim. Close or Escape returns focus to the triggering control.

### Opening, copying and returning

- Use a native anchor for Adzuna without click interception or an extra prompt. Only the browser follows redirects after activation. The visible URL and copy value come from the original string.
- An external action names its destination and indicates **Opens in a new tab**. The student follows instructions on the destination site independently. Leave the selected listing, filters, tab, scroll position and accepted order intact in the original window. No return callback, automatic status prompt or background visit is needed.
- **Copy link** writes the same validated URL as the external action, only on an explicit click or key activation. Announce **Link copied** only after success. On denial or unsupported clipboard access, show **Copy manually** with the selectable, read-only URL and a close control. Do not read the clipboard or copy job text, profile data or local session URLs.
- On return, **Set status → Applied** is a separate, explicit decision. Notify the student of the saved result and where to find it. Never treat opening, copying, preparing bullets or closing a sample as an application. Keep existing expiry and revision checks.
- On narrow screens wrap the controls into a second row above the tabs. Preserve visible focus, logical keyboard order, accessible action names and a polite status announcement without shifting focus. Use text alongside icons. Suppress a stale copy-success message when selection changes.

See [destination rules](business-rules.md#b6-destination-rules) and [step 7 verification](../../plans/job-application-agent-code-generation-plan.md#b6-posting-revision).

## Windows live review screen

**Historical proposal.** The [approved Discover journey](#discover-journey) and [academic amendment](../infrastructure-design/academic-demo-amendment.md) supersede this original screen and its initial limits.

Proposed [Step 7 live amendment](../../plans/job-application-agent-code-generation-plan.md#b6-windows-live-review) for Yiyang's local review only. Keep the existing synthetic preview as a separate launch with no provider access.

1. After the usual sign-in, show **Live sources · Synthetic candidate**. Display the confirmed sample claims, search keywords and a read-only budget by provider. The initial display is **4 remaining** with Adzuna 1, USAJOBS 1 and Gemini 2. Read counts from the server. Show unavailable and disable search when state is uncertain. Never imply these are account-wide quotas.
2. **Review live search** opens a keyboard-accessible confirmation without network traffic to providers. Show exactly what leaves the laptop, the free-only prerequisite, the four-attempt maximum and the warning that failures count. Cancel returns focus. Only Yiyang's **Run live search once** submits. No default submission on page load, Enter in an unrelated field, navigation or reconnect.
3. Announce progress and counters in a live region. Disable repeat submission in every tab using server state. Show each source's outcome, freshness and provenance, including linked Adzuna attribution on each live advert. Label snippets and qualification summaries accurately. Distinguish evaluated fit, no supported fit, unavailable explanation and unevaluated listings. A partial result must remain usable.
4. Reuse the existing [posting controls](#b6-posting-access) and **Set status → Applied**. Show the chosen status in the tracked list after refresh and restart. No link checks, prefetches or automatic application. An external page opens only on the user's click. A sample or unsafe destination stays local.
5. Show consumed, uncertain and unused slots after completion. Explain why unused capacity is locked after the run. Reloading reads the same report. No reset, automatic fallback, retry, scheduled scan, email or model-backed editing controls in this mode. Direct the student to the separate synthetic preview to rehearse other features.

## Discover journey

December 14, 2026 · [Approved implementation](../../plans/job-application-agent-code-generation-plan.md#discover-redesign). The same Discover screen supports full profiles, offline samples and the limited academic session.

1. Sign in. In the full app, upload text-bearing PDF or TXT resumes or paste experience. Review source excerpts, correct or reject claims, resolve conflicts and explicitly confirm before matching. Return to Profile through the confirmed-claims control. The isolated Windows session offers only the confirmed synthetic resume.
2. Enter job keywords and an optional location. The fields affect one search. Sample Search runs locally with fictional jobs, even when live access is locked. Empty fields return all samples. Live Search requires an eligible configuration and an explicit confirmation of the terms sent. A blank live keyword uses the profile role if available. Pressing Enter cannot authorize a live request.
3. Read supported matches and their source evidence. Distinguish sample matching from live AI. Keep jobs available when AI is unavailable. Use the original Adzuna destination and Copy link where available. Mark Applied only after taking that action independently. Saved jobs retain explicit decisions. The academic preview keeps sample decisions only for the running process.
4. Open Settings → Developer Settings for service availability, per-source counts, skipped rows, withheld links and the protected allowance where applicable. Discover explains user-facing failures without surfacing technical details. Use the previous results control to leave an academic sample and return to the protected report.
