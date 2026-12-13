# U01 functional design kickoff

Functional Design closed by Don on December 13 following review of the draft merged at a94981c. Inception has approved one local app and 18 stories. The answers below record the baseline for NFR assessment. Don will also check Canvas for instructor feedback and bring any relevant correction to the team.

- [x] Review the approved unit, story map, requirements and implementation handoffs.
- [x] Compare AGENTS.md and the complete .aidlc-rule-details tree with official v1.0.1 (tag commit e49341dbeb8af82758dd85e96ed7fe9bcf38a447). Both comparisons matched.
- [x] Review team answers and resolve ambiguity.
- [x] Document business logic, rules, entities and frontend interactions for U01, tracing them to the approved stories.
- [x] Review the resulting design together and record the actual approval or requested changes.

## Question 1 — Comparing resume evidence (US-01–03)

Two resumes describe the same project with different wording. How should the student review the two source excerpts before confirming a claim?

A) Show both excerpts together, with a single editable proposed claim and references to the contributing sources.

B) Review the excerpts individually, then let the student select which confirmed wording to keep when resolving the overlap.

X) Other (describe the interaction).

[Answer]: A

## Question 2 — Ranking tied recommendations (US-07–09)

After applying the approved freshness priority and fit criteria, two listings have equal priority and equally strong evidence. What should determine their display order?

A) Prefer the more recent verified posting time when both dates are known, then use a stable listing ID.

B) Use a stable employer/title order, then listing ID, within the tied group.

X) Other (describe a reproducible tie-break).

[Answer]: A

## Question 3 — Partial results (US-10, US-15, US-17)

One source succeeds and another fails. Both options show the source-specific outcome, distinguish old results and preserve earlier successful data. Where should the user first see the failure details?

A) Expand the source-by-source summary above the shortlist as soon as results load.

B) Show a brief partial-results notice above the shortlist with a control to expand source details.

X) Other (describe the default display).

[Answer]: B

## Team handoff

Don coordinates the [NFR requirements plan](job-application-agent-nfr-requirements-plan.md).

## December 13 review for the shared session

[Issue 9](https://github.com/spectre729/info-5940-final/issues/9) contains two individual replies. Preserve these as inputs to the next decision.

| Topic | Dennis | Yiyang | Proposed decision for confirmation |
|---|---|---|---|
| Resume variants | Preserve job-specific phrasing and student choice of existing bullets. | Compare excerpts side by side and let the student confirm wording. | Show both sources together. Distinguish contradictory facts from two compatible descriptions. Preserve original bullets for later job-specific selection. |
| Equally ranked jobs | Prioritize a verified closing deadline, then consider posting-based urgency. | Prefer a newer verified posting; revisit deadline ranking later. | Choose the MVP tie-break explicitly. Use a stable listing ID for residual ties. Label any displayed source deadline with its provenance. |
| Partial results | Emphasize the source that returned usable jobs. | Keep results visible with a short partial-results notice and expandable details. | Present available jobs first, with a concise partial-results notice and source details on demand. |

**Review outcome:** Don selected newer verified postings for the MVP and authorized moving forward under the team's review-by-exception practice. The earlier deadline proposal remains recorded above. Dennis and Yiyang responded positively to the draft in team chat; no separate individual vote is attributed to Alyssa.

**P4 cross-part review:** Reviewed [PR 10](https://github.com/spectre729/info-5940-final/pull/10) at 66e9952. The checklist contains 49 unchecked criteria across 18 stories. Both recording outlines target six minutes. Keep the T1 observations pending until the integrated build is exercised. One documentation correction: the acceptance checklist header says individual approval is pending although the Q5 record says Yiyang approved it for team review.

**Merge handoff:** At the reviewed revision, the P4 diff adds 374 audit lines, removes zero and leaves the shared state file untouched. On integration, retain both branches' audit entries and verify them against their commits. Don coordinates the shared stage update after each actual team decision.
