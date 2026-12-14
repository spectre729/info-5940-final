# U01 code generation plan · review before implementation

Dennis confirmed that this G1 package was approved. The [shared audit](../../audit.md) records the confirmation. Implementation proceeds in the numbered sequence below. Raise changes against a step number.

## Design inputs

Read the [functional design](../job-application-agent/functional-design/business-logic-model.md), [quality targets](../job-application-agent/nfr-requirements/nfr-requirements.md), [technology choices](../job-application-agent/nfr-requirements/tech-stack-decisions.md), [failure patterns](../job-application-agent/nfr-design/nfr-design-patterns.md) and [local setup](../job-application-agent/infrastructure-design/infrastructure-design.md). The data flow is confirmed profile → scan → evidence-backed shortlist → saved decisions and optional delivery. Keep U01 as one deployment. Use only synthetic data for setup and tests.

## Ordered implementation and evidence

- [x] **1. B1 · Dennis — shared contracts and reproducible setup (US-01, US-14, US-18).** Create pyproject.toml, uv.lock, config/example.toml, src/app/contracts/types.py and ports.py in that package. Define distinct profile, claim, evidence, listing and run IDs, profile versions, safe errors and storage ports. Add tests/unit/test_contracts.py and .github/workflows/test.yml. Confirm locked installation in a fresh checkout.
- [x] **2. B1 · Dennis — foundation (US-09, US-13–17).** Create src/app/foundation/{access,storage,audit,recovery}.py, src/app/foundation/migrations/001_initial.sql and tests/integration/{test_foundation_restart,test_restore,test_access}.py. Own encrypted storage, revision checks, user decisions, protected audit, backup manifest and deletion state. Verify clean failure on missing keys and denied private access. See the B1 handoff below for local evidence and pending deployment checks.
- [ ] **3. B2 · Alyssa, Dennis reviews ports (US-01–03, US-08).** Create src/app/profile/service.py, src/app/model_gateway/{client,validation}.py, tests/unit/test_profile.py, tests/property/test_confirmed_profile.py and tests/fixtures/profile.json. Import, correct and confirm versioned claims with source references; validate model output and reject unconfirmed IDs.
- [ ] **4. B3 · Dennis (US-10–11).** Create src/app/delivery/{service,smtp}.py and tests/integration/test_delivery.py. Persist in-app results, capture consent and prevent duplicate attempts on uncertain outcomes.
- [ ] **5. B4 · Dennis and Alyssa (US-04–10, US-15, US-17).** Create src/app/discovery/{sources,scan,scheduler}.py, src/app/shortlist/{ranking,explanations,decisions}.py, tests/fixtures/listings.json, tests/property/test_freshness.py and tests/integration/test_scan.py. Integrate adapters, pasted inputs, partial results, tie-breaks, startup recovery, deduplication and cited explanations.
- [ ] **6. B5 · Alyssa, Yiyang reviews (US-12).** Create src/app/bullets/service.py and tests/property/test_bullet_arrangement.py. Accept only unique existing confirmed IDs, preserve original wording, save only after acceptance.
- [ ] **7. B6 · Alyssa and Dennis, Yiyang reviews (US-01–18).** Create src/app/main.py, src/app/web/routes.py, src/app/templates/{profile,shortlist,job,settings}.html, src/app/static/app.css and tests/integration/test_browser_journey.py. Wire the authenticated flow, including loading, empty, stale, failed and partial states.
- [ ] **8. Code review and T1 · all four.** Add tests/property/test_saved_state.py and tests/integration/test_fixture_journey.py. Update README.md with real setup commands. Create aidlc-docs/construction/job-application-agent/code/code-summary.md and aidlc-docs/construction/build-and-test/{build-instructions,unit-test-instructions,build-and-test-summary}.md. Review actual generated code before approval. Run the P4 criteria and record failures, corrections and reruns; clearly separate fixture replay and live evidence.

## B1 → B2 handoff

Dennis delivers the shared contract, setup steps and a restart test. Alyssa supplies a synthetic confirmed claim with a source reference. Yiyang verifies the expected outcome: on a second laptop the same profile version, claim ID and original excerpt survive restart. Don links the run, checks authorization/restore evidence and coordinates review. A second-laptop restart proves the interface handoff; a separate restore drill proves recovery. B1 starts with steps 1–2, and B2 consumes those contracts.

### B1 implementation evidence

Run `uv sync --locked --python 3.12` and `uv run --locked pytest` from the repository root. The suite uses synthetic claims and a temporary store. It needs permission to bind a local Unix socket for the collector test and uses no provider credentials.

- [x] A clean, non-editable install from the lockfile passed 14 tests on Apple Silicon and Python 3.12.16. The dependency audit reported no known vulnerabilities for audited dependencies. The local app package is outside PyPI audit coverage.
- [x] The checks exercised current profile and evidence after restart, listing decisions and stale revisions, denied access, reconciliation after a lost audit reply, and actual collector receipt replay. A separate TLS smoke check loaded a synthetic certificate and negotiated TLS 1.3.
- [x] The restore test inspected both synthetic profile IDs in the exact backup, deleted one later, and confirmed that the restored database contained only the retained profile and its listing decisions. Wrong key, corrupt snapshot, and unrelated deletion ledger checks prevented publication.
- [x] Follow-up audit checks passed in the 15-test suite. Profile creation, revision, and deletion now record before and after version IDs. The collector accepts both record formats, and a pending operation can still reconcile with its original legacy receipt.
- [x] Collector restart checks passed in the 18-test suite. After SIGTERM or SIGKILL, the next collector reclaimed the abandoned socket and replayed a stored receipt. A live listener and a non-socket file both kept their paths.
- [x] Deletion rollback checks passed in the 20-test suite. Restore rejected an older copy of the same ledger whose generation matched the backup but lagged the independent checkpoint. The recovered database stayed unpublished. Missing checkpoint and checkpoint-volume isolation checks also passed.
- [ ] Repeat the restart check with Alyssa’s source-linked synthetic claim on a second laptop and record the result for B2.
- [ ] Verify actual encrypted primary and recovery mounts, key recovery, browser certificate trust, and the collector’s separate OS identity during local integration. The synthetic storage tests supply test volume identities. Actual recovery timing, raw upload snapshots, scheduled backups, and retention are integrated and tested later in U01.

For macOS integration, provision private directories on separate verified encrypted mounts outside the checkout. Use the macOS volume verifier and Keychain adapter in `foundation/access.py`. Run `python -m app.foundation.audit --help` for collector parameters. The collector account owns the journal directory and socket directory. The app’s group needs socket access and the app identity must stay separate from the collector. Record the independent backup destination and recovery key procedure before testing personal-data safeguards.
