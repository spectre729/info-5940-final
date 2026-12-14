# Presentation outline · AI Job Application Agent

**Recording part 1 · 6:00 target · Yiyang Cheng (yc3259) · Checkpoint 3 · [Approved for rehearsal in Q7](p4-product-review-questions.md#question-7)**

Record one video on a team laptop. Give the presentation first, then begin the separately timed [product demo](p4-demo-script.md). The six segments below cover the product and its LLM integration, the comparison with the original vision, and the team’s experience with AI-DLC. [Final project brief, Step 6](../../../project-final-description.pdf)

### 0:00–0:45 · One graduate, two resumes, one decision

**Show** two short synthetic resume excerpts and one entry-level posting from the demo fixtures. **Open with:** “I’ve just graduated. This job asks for a skill I used on a project, but my two resumes describe what I did differently. Which line would I be comfortable defending in an interview, and is this job worth saving?”

Explain why the team chose repeated job screening. Each new posting sends students and recent graduates back through familiar work: checking the date, rereading requirements, and deciding which experience counts. The vision is a short list a candidate can inspect, save and return to. The candidate decides whether to apply. [Product vision and audience](../../inputs/vision.md)

### 0:45–1:40 · What the LLM contributes

**Show** one confirmed claim beside an exact phrase from the listing. Walk through the approved design: extraction proposes claims with sources, the candidate corrects them, supported retrieval supplies the employer’s text, and the model interprets fit using the confirmed profile. The app checks the references before showing an explanation. Language varies across employers and resumes, so reading both passages together can reveal a relevant connection.

**Speaker cue:** “I can check the model’s reason by opening both citations. If the posting says nothing about work authorization, I still have a question for the employer.” For the upcoming demo, identify the extraction and listing steps as replay. The fit explanation is the planned **live in-app call**. At recording, name the provider/model actually approved, configured and observed on the build. [Grounding and validation requirements](../requirements/requirements.md) · [Approved demo script](p4-demo-script.md)

### 1:40–2:25 · Why one local application

**Show** a single U01 application with five labeled modules. Trace one saved role: M02 supplies the confirmed profile and model gateway, M03 retrieves and deduplicates listings, M05 shows the result, and M04 proposes an order for existing bullets. M01 supplies storage and safeguards across those actions. The approved baseline uses Python 3.12, uv, FastAPI and SQLite for a single-user laptop workflow.

**Explain one technical choice:** seeing the same requisition twice should preserve the candidate’s first save. Application code owns identity, saved state, scan timing and email consent. The model interprets the text. Report any actual stack or provider change with its recorded reason at the comparison below. [Unit and module design](../application-design/unit-of-work.md) · [Technical environment](../../inputs/technical-environment.md)

### 2:25–3:15 · What the Gemini trial revealed

**Show** a small card labeled **P2 standalone provider trial · Gemini 3.8 Flash · one synthetic profile, four listings**. Explain the difference between evidence of absence and absence of evidence. An opening can require clearance while the profile simply gives the reviewer no basis to decide whether the candidate holds it.

**Speaker cue:** “On the first run, all four cases passed the structured checks. Reading the explanations uncovered two that said the candidate lacked a qualification when the profile was silent. Dennis revised the prompt to say what the confirmed profile established. On the same four cases, the second run again passed the structured checks, and all four explanations passed review.”

This establishes what happened in a small provider trial. App-side validation, reliability across repeated runs and the provider chosen for the integrated build require separate evidence. [P2 matching quality check](prototype-team-handoff.md#gemini-matching-quality-check) · [Audit record](../../audit.md)

### 3:15–4:35 · What the team planned and what the build delivered

**Show** the three comparison rows below. Before recording, replace each pending entry with the tested revision, a T1 evidence reference, the observed outcome and any difference from the approved vision. Give one concrete user-visible example in detail and summarize the other rows. If a path failed or could not be exercised, say which part and why. [Six MVP commitments](../../inputs/vision.md) · [Story acceptance checklist](p4-acceptance-checklist.md)

| Planned in the vision | Integrated observation to fill from T1 |
| --- | --- |
| **MVP-01 and MVP-03** · Confirm a profile and explain fit with citations. | Pending. Did the explanation use the corrected claim, quote the received listing and keep work authorization unknown? Identify the tested model, both citations and any gap. |
| **MVP-02 and MVP-04** · Scan while running, prioritize verified recent postings and preserve saved decisions. | Pending. Report observed freshness and repeat-listing behavior. Identify evidence for scheduled or catch-up scans separately from the manual replay in the demo. |
| **MVP-05 and MVP-06** · Deliver in-app by default with optional opted-in email, and review an arrangement of original bullets. | Pending. Report what was observed for delivery and for rejecting or accepting an arrangement. Distinguish a mail simulation from verified SMTP delivery. |

**Close the comparison** by answering whether the built LLM workflow delivered the original vision. For one observed difference, give its consequence for the graduate and the team’s recorded reason. If the tested behavior matches the plan, point to the evidence. The P2 trial and an approved script cannot fill these T1 entries. [Team handoff and final checks](prototype-team-handoff.md)

### 4:35–6:00 · What AI-DLC helped the team see, and what to change

**Helped · 25 seconds.** The recovery question initially had an ambiguous answer. The clarification gate led the team to specify two different limits: at most four hours to restore service and at most 24 hours of saved changes lost during active use. Show US-16 and explain what a reviewer can now measure in a restore drill. Report the drill outcome only if T1 supplies it. [Recovery decision](../requirements/enabled-extension-follow-up-questions.md) · [US-16](../user-stories/stories.md)

**Friction · 25 seconds.** Use Yiyang’s P4 experience: all four first drafts existed before the presenter chose the candidate, where the model call would appear, or what uncertainty to show. Yiyang asked to recover the review process. The subsequent choices gave the demo one graduate, one inspectable call and one unanswered eligibility question. Identify the individual document checkpoints as a local P4 agreement. Don coordinated the formal team workflow. [P4 decisions and review sequence](p4-product-review-questions.md) · [Audit record](../../audit.md)

**Critique · 25 seconds.** Two proposals for the team to endorse or revise before recording: next time, bring a candidate decision and a sample evidence pair to the kickoff before drafting the recording materials. For the framework itself, add a lightweight prompt for supporting tasks to name the decision owner, unresolved choice and next review point. That would have exposed the P4 choices earlier without opening another formal stage. Confirm with Don and the team that the final reflection represents their experience.

**Transition · 10 seconds.** “Let’s follow that graduate now. We’ll correct one claim, open the two sources behind a fit explanation, and decide whether to keep the job.” End the presentation timer here; start the demo timer on the local profile screen.

**Before recording:** Yiyang reconciles the comparison with Don’s T1 record, Dennis’s verified setup and Alyssa’s integrated evaluation. Use the same synthetic claim/listing pair as the demo, obtain the team’s wording for the critique, and time the presentation aloud. If it exceeds seven minutes, shorten the module walkthrough and retain the planned-versus-built evidence and both parts of the critique.
