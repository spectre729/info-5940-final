# U01 functional design kickoff

Team review draft based on main at bec2010. Inception has approved one local app and 18 stories. The first team action is to answer the questions below and return this plan to the shared Codex session. Don will also check Canvas for instructor feedback and bring any relevant correction to the team.

- [x] Review the approved unit, story map, requirements and implementation handoffs.
- [x] Compare AGENTS.md and the complete .aidlc-rule-details tree with official v1.0.1 (tag commit e49341dbeb8af82758dd85e96ed7fe9bcf38a447). Both comparisons matched.
- [ ] Review team answers and resolve ambiguity.
- [ ] Document business logic, rules, entities and frontend interactions for U01, tracing them to the approved stories.
- [ ] Review the resulting design together and record the actual approval or requested changes.

## Question 1 — Comparing resume evidence (US-01–03)

Two resumes describe the same project with different wording. How should the student review the two source excerpts before confirming a claim?

A) Show both excerpts together, with a single editable proposed claim and references to the contributing sources.

B) Review the excerpts individually, then let the student select which confirmed wording to keep when resolving the overlap.

X) Other (describe the interaction).

[Answer]:

## Question 2 — Ranking tied recommendations (US-07–09)

After applying the approved freshness priority and fit criteria, two listings have equal priority and equally strong evidence. What should determine their display order?

A) Prefer the more recent verified posting time when both dates are known, then use a stable listing ID.

B) Use a stable employer/title order, then listing ID, within the tied group.

X) Other (describe a reproducible tie-break).

[Answer]:

## Question 3 — Partial results (US-10, US-15, US-17)

One source succeeds and another fails. Both options show the source-specific outcome, distinguish old results and preserve earlier successful data. Where should the user first see the failure details?

A) Expand the source-by-source summary above the shortlist as soon as results load.

B) Show a brief partial-results notice above the shortlist with a control to expand source details.

X) Other (describe the default display).

[Answer]:

## Team handoff

Don drives the shared review. Alyssa brings conflicting synthetic resume excerpts, Dennis checks the available source/status fields, and Yiyang checks the proposed interactions against the stories. For asynchronous review, reply with Q1, Q2 and Q3 choices and any requested changes. Don will enter the agreed answers after team review. Resume from this plan before generating the four design documents.

## December 13 review for the shared session

[Issue 9](https://github.com/spectre729/info-5940-final/issues/9) contains two individual replies. Preserve these as inputs to the next decision.

| Topic | Dennis | Yiyang | Proposed decision for confirmation |
|---|---|---|---|
| Resume variants | Preserve job-specific phrasing and student choice of existing bullets. | Compare excerpts side by side and let the student confirm wording. | Show both sources together. Distinguish contradictory facts from two compatible descriptions. Preserve original bullets for later job-specific selection. |
| Equally ranked jobs | Prioritize a verified closing deadline, then consider posting-based urgency. | Prefer a newer verified posting; revisit deadline ranking later. | Choose the MVP tie-break explicitly. Use a stable listing ID for residual ties. Label any displayed source deadline with its provenance. |
| Partial results | Emphasize the source that returned usable jobs. | Keep results visible with a short partial-results notice and expandable details. | Present available jobs first, with a concise partial-results notice and source details on demand. |

**Decision needed:** For jobs already tied on fit and freshness, choose (1) newer verified posting, or (2) earliest verified closing deadline when both are available, falling back to (1). Confirm or amend the proposed resume and partial-results interactions. Record the team's actual answers in the fields above before generating the design artifacts.

**P4 cross-part review:** Reviewed [PR 10](https://github.com/spectre729/info-5940-final/pull/10) at 66e9952. The checklist contains 49 unchecked criteria across 18 stories. Both recording outlines target six minutes. Keep the T1 observations pending until the integrated build is exercised. One documentation correction: the acceptance checklist header says individual approval is pending although the Q5 record says Yiyang approved it for team review.

**Merge handoff:** At the reviewed revision, the P4 diff adds 374 audit lines, removes zero and leaves the shared state file untouched. On integration, retain both branches' audit entries and verify them against their commits. Don coordinates the shared stage update after each actual team decision.
