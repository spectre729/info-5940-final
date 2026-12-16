# Product demo script · AI Job Application Agent

**Recording part 2 · 6:00 target · Yiyang Cheng (yc3259) · Checkpoint 2 · [Approved for rehearsal in Q6](p4-product-review-questions.md#question-6)**

**The decision on screen:** A recent graduate has found an entry-level role. Does the posting give them enough reason to save it, and which original resume bullet would they lead with? Begin directly after the [presentation](p4-presentation-outline.md). The times below include narration, clicks, model latency and time to read the evidence.

### Run the full app in Docker

Use the [full-app Docker deployment](../../construction/job-application-agent/code/docker-full-app.md) on port 8444 for the workflow below. The verified synthetic configuration runs the full profile, fit, and bullet review services with replayed model responses. Label those responses as replay in the recording. Enable the configured live model explicitly before showing a live model call, and identify the mode and outcome on screen.

### Docker walkthrough option

Use **Discover** to show live public listings and their source labels. Describe **Match Insights** there as local skill overlap. Then open **Model replay** and introduce the fictional reporting analyst case. Replay extraction, inspect a source, correct the campus showcase claim, reject the availability claim, and keep both technical bullets. Confirm and replay the fit. Open both citations and show the unconfirmed Tableau requirement and unknown work authorization. Run the rejected response to show validation. Replay the bullet order, reject it, then request it again and accept it. Label all three actions as synthetic model responses validated by the running app. If the optional live request is available and approved, label it as a live attempt and report its actual outcome separately. [Docker runbook](../../construction/job-application-agent/code/docker-live-demo.md#6-demonstrate-the-model-workflows)

### Before the take

- Rehearse on the integrated build on a teammate’s laptop. Start signed in to a disposable account with email off. Queue Alyssa’s versioned synthetic resumes, pasted profile and listing text. Pick a corrected claim that genuinely supports a phrase in the chosen listing. Verify the posting is silent on work authorization. Keep the exact claim and listing phrase on the presenter’s cue sheet.
- Use the same profile and saved state throughout. Prepare two listing batches at a fixed clock: first, a successful scan with a posting exactly 72 hours old, an older posting and an undated one; second, a repeat of the chosen listing from the working source and a simulated failure from the other source. Have two confirmed original bullets available.
- Label the origin of what the viewer sees, using spoken cues or captions if the app has no mode indicator. Use **Extraction replay**, **Listing fixture replay**, and **Live in-app fit explanation** at their respective steps. Identify the team-selected provider/model from the actual configuration; keep keys and private data off screen. For the bullet proposal, label the tested mode used on the take. Corrections, save, refresh, reject and accept are real user actions in the running app.
- Use the build’s actual controls. If scanning starts interpretation automatically, introduce the live call immediately before triggering that scan. Then show the resulting explanation for the same listing. During rehearsal, time both the call and the complete take. The separate credential-free acceptance replay is covered by US-18.1.

### 0:00–0:30 · Set up the decision (US-01.1)

**Show:** Open the two synthetic resumes side by side, then move to the local profile import. Select both files, add the prepared profile text and an entry-level preference.

**Say:** “I’ve just graduated, and I have two versions of my resume. They describe the same project a little differently. Today I want to decide whether one entry-level opening is worth following up on. I’ll start with the line from my own experience that I’d be comfortable discussing in an interview.”

### 0:30–1:25 · Correct the evidence (US-02.1, US-02.2)

**Do:** Show **Extraction replay**. Open the conflicting claim and its two sources. Read the relevant resume phrase, correct the proposed value, reject a separate unsupported suggestion and confirm. Pause on the corrected claim and its source.

**Say:** “These extraction suggestions were replayed from our synthetic case. Here’s where I’d change one. The resume says ‘[read the short source phrase].’ This version of the claim goes further than that. I’ll correct it to ‘[read the corrected wording].’ I’ll also drop this other suggestion. When I confirm, this is the experience the app can draw on to explain a match.”

### 1:25–2:10 · Find the role (US-05.1, US-06.1, US-07.1, US-07.2)

**Do:** Paste one job description. Show **Listing fixture replay** and run the first batch. Point out the 72-hour boundary, an older listing and an unknown date. Open the role paired with the corrected claim. If the scan triggers the live call, give the next segment’s live-call cue now.

**Say:** “I can paste a job I found myself. For the search results, I’m replaying a fixed set of listings so you can see exactly what the app received. At our demo clock this posting is exactly 72 hours old. Here’s an older one, and here’s one with no reliable posting date. They were fetched together. I’m going to look more closely at this role.”

### 2:10–3:40 · Watch the model explain fit (US-07.3, US-08.1, US-13.1)

**Do:** At the actual call, show **Live in-app fit explanation**. Trigger interpretation through the app’s normal flow, or follow the call initiated by the scan. While it runs, keep the relevant listing text visible. When the result arrives, open both citations and give the viewer time to read each one. Point to the eligibility wording.

**Say at the trigger:** “The listing is still a fixture. The app is now sending the confirmed profile evidence and the received listing text to [actual configured model] for a fit explanation.”

**Say with the result visible:** “Let’s check its reason. The employer asks for ‘[read the exact listing excerpt].’ This citation takes me to ‘[read the corrected claim],’ and I can trace that back to my resume. That’s one concrete reason for me to keep reading. I also want to know about work authorization. This posting doesn’t say, so eligibility is unknown. That’s a question I’d take to the employer.”

### 3:40–4:35 · Save the role and refresh (US-09.1, US-09.2, US-10.1, US-15.2)

**Do:** Save the role. Keep its title and source ID in view before refreshing. Label the second batch **Listing replay · one simulated source failure**. Show the role once with its saved status, the partial scan label and the failed source’s last successful retrieval. Point out the in-app delivery setting.

**Say:** “There’s enough evidence here for me to save this job. Now the working source returns it a second time. Here it is in my saved list, and it hasn’t popped up as a new recommendation. We simulated an outage on the other source. Its last successful update is still visible, so I can tell which results might be stale. My results are here in the app, with email off.”

### 4:35–5:45 · Choose what to emphasize (US-12.1, US-12.3)

**Do:** Open bullet review for that saved role. Identify the proposal mode on screen. Follow one bullet to its original resume text. Reject the first proposal, then reopen the profile and show its original bullets. Request a valid proposal again, accept it for this job and reopen its saved order.

**Say:** “If I follow up on this role, I’d like the relevant project to be easy to find. Here’s a proposed order. I can open this bullet and read the original line. Let me decline the arrangement first. When I go back to my profile, the original bullets are still there. Now I’ll accept this order for the selected role. When I reopen the job, you can see which bullet I chose to lead with.”

### 5:45–6:00 · Return to the decision

**Show:** End on the saved role and the first accepted bullet. **Say:** “I’ve saved one opening, I can point to the experience that supports it, and I know what I still need to ask. The next move is mine.”

### If the take departs from rehearsal

| What happens | What to show or say |
| --- | --- |
| The model call is slow or unavailable | Use the wait to read the source evidence. If the call fails, show the factual listing and the actual unavailable status. Re-record this segment when the call works, or insert a clearly dated earlier capture of an actual in-app call from the same tested build and fixture. Label the capture as recorded earlier. A mock response or Dennis’s standalone Gemini trial cannot establish that this step ran in the app. |
| The explanation has a bad citation, assumes authorization, or the shortlist is empty | Show the observed result. An empty shortlist is valid. Record a mismatch for review if the output invents evidence. Resume the planned save-and-bullet story only on a run with a genuinely supported match. |
| Live job sources are unavailable, or the take runs long | Keep the listing replay label visible; the primary take already uses fixtures. To trim time, prefill pasted text or shorten navigation. Preserve both citations, the unknown authorization field and the reject/accept comparison. If the six-minute target is missed, time the next rehearsal against the 5–7 minute limit. |

Use the [acceptance checklist](p4-acceptance-checklist.md) for T1 evidence. The recording shows selected user actions; overlapping triggers, full failure coverage and other unshown clauses have separate checks.
