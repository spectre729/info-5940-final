# P4 product review questions

**Decision owner:** Yiyang Cheng (yc3259), Part 2. Enter one letter after each `[Answer]:` tag. Use C to describe another preference. The choices guide the P4 drafts. Both approved personas and all 49 acceptance criteria remain in scope.

## Question 1

Whose decision should connect the opening of the presentation to the end of the demo?

**I recommend B.** The graduate can correct a claim that differs across two resumes, use it to judge one entry-level role, then return to that saved role after a refresh. That gives the audience one decision to follow across the recording. A works especially well if Alyssa’s clearest fixture pairs a coursework excerpt with an internship requirement. [Approved personas](../user-stories/personas.md)

A) Follow a student deciding whether a project from coursework supports an internship requirement. Use the correction to show how the student can avoid overstating experience.

B) Follow a recent graduate comparing entry-level jobs across resume versions. Use the correction and the repeat listing to show how the graduate can resume a saved decision.

C) Other (describe the candidate and decision).

[Answer]: B

## Question 2

Where should the audience see the actual model call in the running product?

**I recommend B.** A viewer can read the corrected claim and the employer’s words side by side, hear the model’s explanation, and judge whether the evidence supports saving the role. This choice needs a tested interpretation call and time to inspect both citations. A offers a simpler input and output to show early in the demo, particularly if extraction is the more reliable call during rehearsal. For either choice, label the replayed steps and verify the actual call on the integrated build. [Demo draft](p4-demo-script.md)

A) During extraction. Show a synthetic resume passage, the proposed claim and the candidate’s correction. Use labeled listing fixtures for the scan.

B) During fit explanation. Start with labeled extraction replay, then show the model interpret the corrected profile and a fixture listing. Open both citations so the audience can check the explanation.

C) Other (describe the moment to capture).

[Answer]: B

## Question 3

Which uncertainty should the presenter use to explain why the candidate still needs to read the source?

**I recommend A.** If the listing asks for SQL and says nothing about work authorization, the presenter can show the SQL evidence and explain exactly what the candidate still needs to ask the employer. B is a better example if the listing states a requirement clearly and the candidate’s confirmed profile is silent. In that case the presenter should say that the profile does not establish the qualification. Both examples depend on what the synthetic source actually says. [Approved stories US-07 and US-08](../user-stories/stories.md)

A) The listing is silent on work authorization. Show that fit can be supported even when eligibility is unknown.

B) The listing explicitly requires a qualification that the confirmed profile does not establish. Show the exact requirement and explain what the reviewer could verify next.

C) Other (describe an uncertainty the synthetic inputs should illustrate).

[Answer]: A

**Answer record.** The three fields were blank in the local copy when inspected. Yiyang supplied B/B/A explicitly in chat. Each choice matches a listed option, and all three can be demonstrated in one candidate journey.

Use the chosen case when Alyssa’s fixtures support it. Record an unavailable fixture as a rehearsal dependency. The [checklist](p4-acceptance-checklist.md) retains both uncertainty cases for acceptance review.

## Review sequence

1. **Answer the three questions.** Enter your choices above and tell the agent when they are ready. The agent will read them and clarify any ambiguity with you before making dependent changes.
2. **Approve the proposed plan.** The agent will explain how your answers affect the existing drafts, which edits it proposes, and how it will validate them. Execution waits for your explicit approval of that plan.
3. **Review one document at a time.** The order is acceptance checklist, demo script, presentation outline, then documentation consistency review. At each checkpoint, review the named draft and either request revisions or explicitly approve it. The agent will return a revised draft to the same checkpoint and wait for your decision before moving on.
4. **Validate the approved documents.** After the fourth approval, check coverage, timing, links and consistency. Bring any needed content change back to you for review. These are Yiyang’s P4 checkpoints. Don coordinates formal team stages.

A commit, push, merge or pull request requires separate explicit authorization from Yiyang. Cross-part review follows an authorized handoff.

## Proposed P4 execution and review plan

The purpose is to prepare reviewable product documents before G1. The [approved stories](../user-stories/stories.md), [requirements](../requirements/requirements.md) and [U01 map](../application-design/unit-of-work-story-map.md) govern coverage. Recording choices determine which examples get screen time. Each approval below covers only the P4 document presented.

- [x] **1. Acceptance checklist preparation and verification.** Revised the [checklist](p4-acceptance-checklist.md) and verified all 18 story statements, 49 criteria, requirement references and U01 assignments. All criteria remain **Not run**. Both personas are covered.
  - [x] **Yiyang’s checklist approval.** Approved for team review in Question 5.
- [x] **2. Demo script preparation and verification.** Revised the [demo script](p4-demo-script.md) for the B/B/A journey. Verified its six-minute timing plan, evidence-mode cues, criterion references and links. Actual timing and app behavior await rehearsal.
  - [x] **Yiyang’s demo script approval.** Approved for rehearsal in Question 6.
- [x] **3. Presentation outline preparation and verification.** Revised the [outline](p4-presentation-outline.md) against Step 6, the six MVP commitments, the Gemini preflight and the approved demo. Verified the six-minute timing plan and references. The integrated comparison and team retrospective await recording evidence and team input.
  - [x] **Yiyang’s presentation outline approval.** Approved for rehearsal in Question 7.
- [x] **4. Documentation consistency review preparation.** Reconciled the reviewed documents with the team sources, workflow records and evidence boundaries; checked the [review](p4-consistency-review.md) and its references.
  - [x] **Yiyang’s consistency review approval.** Approved in Question 8.
- [x] **5. Final document validation and Git submission summary.** Verified the 18 story statements, 49 verbatim criteria, requirement references, five U01 module assignments and supporting modules. Checked all 65 local link occurrences in the four deliverables, including anchors, both six-minute timing plans, and the replay, live-call and preflight labels. [PR #10](https://github.com/spectre729/info-5940-final/pull/10) merged as `1f220d2`. [Don’s cross-part review](../../construction/plans/job-application-agent-functional-design-plan.md#december-13-review-for-the-shared-session) identified the stale checklist approval label, now corrected. Product criteria remain Not run. Rehearsal and integrated T1 evidence are pending.

**Dependencies.** Alyssa’s versioned P3 fixtures and answer key must support the corrected claim, exact listing excerpt, silent work authorization field, repeat listing and original bullets. Don’s shared review governs provider and design decisions. An integrated build on a teammate’s laptop, a working configured model, Dennis’s verified setup, T1 results, timing from rehearsal and the team’s own retrospective are needed to finalize claims for recording. Optional SMTP verification is still pending. The proposed in-app-only demo can proceed to drafting with email off.

## Question 4

Does Yiyang approve the proposed P4 plan and authorize work on the acceptance checklist as the first review item?

A) Approve the plan and begin checklist review.

B) Request changes to the plan (describe the changes).

C) Other (describe the desired next step).

[Answer]: A

Yiyang explicitly approved the plan in chat and authorized Checkpoint 1 only.

## Question 5

Does Yiyang approve the revised acceptance checklist as the P4 document for subsequent team review?

A) Approve the checklist for team review.

B) Request revisions (identify the criterion or section).

C) Other (describe the desired next step).

[Answer]: A

Yiyang explicitly approved the checklist for team review in chat and authorized Checkpoint 2.

## Question 6

Does Yiyang approve the revised product demo script for subsequent rehearsal on the integrated build?

A) Approve the demo script for rehearsal.

B) Request revisions (identify the segment or cue).

C) Other (describe the desired next step).

[Answer]: A

Yiyang explicitly approved the demo script for rehearsal in chat and authorized Checkpoint 3.

## Question 7

Does Yiyang approve the revised presentation outline for team rehearsal?

A) Approve the outline for team rehearsal.

B) Request revisions (identify the segment or comparison row).

C) Other (describe the desired next step).

[Answer]: A

Yiyang explicitly approved the presentation outline for rehearsal in chat and authorized Checkpoint 4.

## Question 8

Does Yiyang approve the documentation consistency review for final P4 document validation and preparation of the Git submission summary?

A) Approve and proceed to final validation and the Git submission summary.

B) Request revisions (identify the finding or section).

C) Other (describe the desired next step).

[Answer]: A

Yiyang explicitly approved the consistency review in chat and authorized final document validation and submission-summary preparation. Commit, push and PR creation await separate authorization.
