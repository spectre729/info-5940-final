# AI Job Application Agent

A locally hosted job discovery and application preparation assistant for college students and recent graduates. The application helps candidates discover relevant opportunities, evaluate fit using confirmed resume evidence, and organize their job search without inventing qualifications or submitting applications on their behalf.

Originally developed by a four-person team for Cornell University's INFO 5940 course in Fall 2026. This repository contains the completed course project, not a production recruiting service.

**Try it:** [Sample demo](#sample-demo) uses fictional data and scripted model responses, with no paid API calls or provider credentials. Docker and a local HTTPS certificate are required.

## What it does

- **Candidate profile:** Import resumes or paste profile text, then confirm, correct, defer or reject extracted claims before matching.
- **Job discovery:** Search supported sources, deduplicate listings, prioritize postings within 72 hours, and label missing or uncertain dates.
- **Evidence-based matching:** Inspect explanations, source details, qualification gaps and uncertainty; save or hide opportunities.
- **Resume bullet review:** Preview a job-specific ordering of confirmed, existing resume bullets without changing their text or inventing qualifications.
- **Optional email delivery:** Configure consent-based delivery with duplicate-send safeguards. Email is off by default.
- **Local state and recovery:** Persist profile, search and shortlist decisions, support backup and recovery, and protect sensitive operations through local authentication and request validation.

Applications and recruiter outreach remain with the user.

## Architecture

In this conceptual view, the browser connects to FastAPI over HTTPS. FastAPI coordinates profile review, discovery, matching, bullet review and email. Discovery calls job source adapters, and the model gateway supports profile review, discovery and matching. SQLite stores application state for backup and recovery. The app also records protected audit events and uses a configured SMTP transport when email is enabled.

```mermaid
flowchart TD
    U["Student / recent graduate"] --> UI["Local web interface"]
    UI -->|"HTTPS + session"| API["FastAPI application"]
    API --> P["Profile and confirmed claims"]
    API --> D["Discovery and scheduling"]
    API --> R["Matching and resume bullet review"]
    API --> M["Consent-based email delivery"]
    D --> S["Job source adapters"]
    P --> L["Model gateway"]
    D --> L
    R --> L
    P --> DB[("SQLite persistence")]
    D --> DB
    R --> DB
    M --> DB
    M --> SMTP["Configured SMTP transport"]
    DB --> B["Backup and recovery"]
    API --> A["Protected audit logging"]
```

| Component | Technology / approach |
| --- | --- |
| Application | Python 3.12, FastAPI, Uvicorn, Pydantic |
| Interface | Jinja2 and JavaScript |
| Storage | SQLite |
| Model integration | OpenAI; optional Gemini |
| Job discovery | Source adapters, freshness filtering and deduplication |
| Deployment | Docker Compose; uv for dependency management |
| Testing | pytest, Hypothesis, synthetic fixtures and dependency audit |

An LLM can recognize related experience when a listing and a resume use different wording. In live mode it proposes profile claims, plans searches, explains fit and orders bullet IDs. The app validates references against the confirmed profile and listing, handles retrieval, scheduling and persistence, and can show factual listings when explanations fail. Sample mode uses scripted responses; it tests the workflow without measuring live model accuracy.

## Testing and limitations

- The project records report **316 passing tests** in the final documented application checks. See [AI-DLC state tracking](aidlc-docs/aidlc-state.md#full-app-in-docker).
- The team recorded **49 of 49 acceptance criteria passed across 18 user stories**. The [T1 acceptance report](aidlc-docs/construction/build-and-test/t1-acceptance.md) distinguishes automated replay, follow-up confirmation and team-confirmed observations. These results come from course-project evaluation. The project handoff records formal Build and Test approval as pending.
- The final documented live model was OpenAI GPT-6.1 Terra (`gpt-6.1-terra`); a fictional live check verified four resume claims and two Match Insights citations. Search planning and bullet ordering were tested using mocks. Gemini is an optional alternative. Model and provider availability can change.
- Real inbox delivery was not established by the recorded synthetic delivery tests and TLS probes. No production adoption, end-to-end reliability or model accuracy claim is made.
- Live provider requests may incur charges and send resume or listing text to the configured provider. Start with fictional data and sample mode.

## Team and contributions

| Member | Contributions |
| --- | --- |
| Don Seo | AI-DLC coordination, bullet review, evaluation fixtures and acceptance review |
| Yiyang Cheng | Product scope, profile and model gateway, discovery, frontend integration and acceptance evidence |
| Dennis Chen | Storage, backend, delivery and Docker launchers |
| Alyssa Cohen | Profile and shortlist review, matching evidence and evaluation |

The team used **Codex** with **AI-DLC v1.0.1**. One teammate drove the agent during shared sessions. Implementation was coordinated through [handoffs](aidlc-docs/inception/plans/prototype-team-handoff.md), pull requests and cross-part review. The [T1 report](aidlc-docs/construction/build-and-test/t1-acceptance.md) distinguishes automated checks from team observations.

Selected implementation references for Dennis's contributions:

- [Storage and data contracts](https://github.com/spectre729/info-5940-final/commit/c7859477ffac8d392fd6078cbefbc48585922aae)
- [Delivery](https://github.com/spectre729/info-5940-final/commit/f8e40a46df1c91f67923a572170f01ed74861906)
- [Backend integration](https://github.com/spectre729/info-5940-final/commit/f3241eeae7c8d82306ed8a6377b037ce6264344b)
- [Docker demo](https://github.com/spectre729/info-5940-final/commit/00024df7a36aa663f1cd2c29754611840da05c59)
- [Full Docker launcher](https://github.com/spectre729/info-5940-final/commit/9e514cd58baa12464815f16cfade45f8d47ca759)

## First-time setup

Install Git and clone the repository once for either workflow.

```sh
git clone https://github.com/spectre729/info-5940-final.git
cd info-5940-final
```

For the [sample demo](#sample-demo), skip the test setup below.

### Run the tests

Install uv and run these commands on Linux (CI uses Ubuntu 24.04). The storage tests require POSIX filesystem permissions.

```sh
uv sync --locked --python 3.12
uv run --locked pytest
uv run --locked pip-audit --local
```

For a focused [P3 evaluation](tests/fixtures/p3-evaluation.md), run `uv run --locked pytest -q tests/integration/test_p3_discovery.py tests/integration/test_b5_profile_handoff.py tests/integration/test_bullet_review.py tests/property/test_bullet_arrangement.py`. Synthetic tests need no provider credentials.

<a id="sample-demo-for-graders"></a>

## Sample demo

On Windows, macOS or Linux, install and start Docker with Linux containers and Compose. Install `mkcert` for local HTTPS. Follow the [fixture setup](aidlc-docs/construction/job-application-agent/code/docker-live-demo.md#start-with-fixtures) to create a trusted certificate for 127.0.0.1 and check Docker file access. In an external `demo.env`, set `DEMO_TLS_CERT` and `DEMO_TLS_KEY` to absolute PEM file paths. Replace `/absolute/path/demo.env` in both commands with your file's absolute path and run from the repository root.

```sh
docker compose --env-file "/absolute/path/demo.env" -f docker/demo/compose.yaml up --build -d
docker compose --env-file "/absolute/path/demo.env" -f docker/demo/compose.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo token
```

Open [the demo](https://127.0.0.1:8443) within two minutes, enter the token and choose **Sample Search**. This restricted workflow uses fictional data and needs no API keys.

## Start the full app and configure models

The [full launcher](aidlc-docs/construction/job-application-agent/code/docker-full-app.md) requires macOS, Docker, uv, a native TOML configuration pointing to three distinct unlocked encrypted APFS volumes, and the external TLS settings above. Supply `--settings PATH` and `--env-file PATH` before the Compose command for custom locations.

```sh
uv run --locked python scripts/docker_full.py up --build -d
uv run --locked python scripts/docker_full.py exec -T app /opt/job-agent/.venv/bin/python -m app.docker_full token
```

Enter the token at [the full app](https://127.0.0.1:8444) within two minutes. Start with the [fictional resume](aidlc-docs/construction/job-application-agent/code/output/pdf/ashby-demo-resume.pdf) and sample mode.

For live use, set `DEMO_PROVIDER_DIR` in the external env file to a private directory containing one file per credential. Keep keys, tokens, private files and env files outside Git. Live requests may incur charges and send resume or listing text to the provider.

- For the default live model, OpenAI GPT-6.1 Terra, provide `openai_api_key`, `adzuna_app_id`, `adzuna_api_key`, `usajobs_api_key` and `usajobs_email`. Run `uv run --locked python scripts/docker_full.py --live --manual-scans up --build -d` to keep automatic scans paused.
- To opt into Gemini, add `--model-provider gemini` before `up`, set `DEMO_GEMINI_MODEL` and replace the OpenAI key file with `gemini_api_key`.
- Optional email delivery requires SMTP settings in the native configuration, a private `smtp_password` file and the `--live --smtp` flags.
