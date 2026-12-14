# U01 NFR requirements plan

**Review baseline prepared for the shared G1 review.** Don coordinates the assessment. Start from the [reviewed functional design](../job-application-agent/functional-design/business-logic-model.md), [NFR-01 through NFR-09](../../inception/requirements/requirements.md), and [Dennis's preflight](../../inception/plans/prototype-team-handoff.md#p2-preflight-results).

- [x] Carry forward the approved requirements for the single-user local app, its scheduled scans and supported providers.
- [ ] Confirm measurable capacity, performance and test-tool choices below against the sample data and demo laptops.
- [ ] Record the agreed requirements and technology decisions, then review before NFR Design.

| Area | Existing baseline and verification |
|---|---|
| Reliability | One active scan. Source timeout 15 s, model timeout 45 s, at most one transient retry. Exercise an unavailable source, a restart and a model timeout; check saved results, safe status and lock release. |
| Recovery | Restore usable saved state within four hours; maximum 24 hours of active-use data loss. Measure restore duration and compare recovered profile and saved listing IDs against the backup. |
| Security | Authenticated local access, TLS, encrypted private data and backups, controlled keys and protected redacted audit events. Test with synthetic inputs and verify deletion survives restore. |
| Accessibility | Complete the core journey by keyboard. Distinguish empty, stale, partial and failed results using text. |
| Reproducibility | Python 3.12, uv and locked dependencies. Separate deterministic fixture tests from live-provider evidence. Record provider/model selection and any change from the original input baseline before integration. |

**Dennis's parallel task:** Outline the local store and key location, backup schedule and retention, and a restore procedure that respects deletions. Give a teammate the proposed setup steps and identify which parts have already been exercised. Bring the options to NFR and Infrastructure Design. Alyssa can provide fixture sizes; Yiyang can check the targets against the demo journey.

## Question 1 — What workload should represent the baseline laptop test?

A) Two resumes and 25 listings per scan in the synthetic fixture set.

B) Five resumes and 100 listings per scan in the synthetic fixture set.

X) Other (give resume and listing counts plus the target laptop).

[Proposed answer]: A — proposed small reference workload.

## Question 2 — How quickly should a saved shortlist become usable after opening its view?

A) Within two seconds for at least 19 of 20 local runs at the chosen workload.

B) Within five seconds for at least 19 of 20 local runs at the chosen workload.

X) Other (specify the threshold and measurement method).

[Proposed answer]: A — proposed local acceptance target.

Measure with the local server ready and saved data present. Record laptop, fixture size and timings. Measure external scan latency separately.

## Question 3 — Which framework should generate property-based tests?

A) Hypothesis with pytest, using reproducible failures for profile, sorting and saved-state invariants.

B) Another Python property-testing framework (name it and explain how failures are reproduced).

X) Other (describe a proposal satisfying the enabled full property-based testing requirement).

[Proposed answer]: A — proposed pytest and Hypothesis.
