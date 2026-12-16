# Job Application Agent Â· INFO 5940

Students often read the same listings across several boards and compare each one with multiple resumes. This app builds a profile from evidence the student confirms, then shows why a job may fit, what is missing and which details remain unknown.

**Graders can start with the [Sample Demo](#sample-demo-for-graders).** It uses fictional data and requires no API keys, Python installation or paid calls.

## Team and process

| Member | NetID | Contributions |
| --- | --- | --- |
| Don Seo | ds2549 | AI-DLC coordination, bullet review, evaluation fixtures and acceptance review |
| Yiyang Cheng | yc3259 | Product scope, profile and model gateway, discovery, frontend integration and acceptance evidence |
| Dennis Chen | dc777 | Storage, backend, delivery and Docker launchers |
| Alyssa Cohen | ac2726 | Profile and shortlist review, matching evidence and evaluation |

The team used **Codex** with **AI-DLC v1.0.1**. One teammate drove the agent during shared sessions. The team coordinated implementation through [handoffs](aidlc-docs/inception/plans/prototype-team-handoff.md), pull requests and cross-part review. The [T1 report](aidlc-docs/construction/build-and-test/t1-acceptance.md) distinguishes automated checks from team observations.

## What the full app does

1. Import resumes or paste profile text. Confirm, correct, defer or reject extracted claims before matching.
2. Run a sample or live search. The app deduplicates listings, prioritizes postings within 72 hours and labels missing dates as unknown. Review evidence and gaps in Match Insights, then save or hide jobs.
3. Preview a job-specific order of existing resume bullets. Accept to save it for that job or reject to retain the previous order. The app leaves the original text intact. Applications and recruiter outreach stay with the user.

**OpenAI GPT-6.1 Terra (`gpt-6.1-terra`) is our final implemented and tested live model.** The [full-app live check](aidlc-docs/aidlc-state.md#full-app-in-docker) verified four resume claims and two Match Insights citations. We tested search planning and bullet ordering with mocks. Gemini is an optional alternative.

An LLM can recognize related experience when a listing and a resume use different wording. In live mode it proposes profile claims, plans searches, explains fit and orders bullet IDs. The app validates references against the confirmed profile and listing, handles retrieval, scheduling and persistence, and can show factual listings when explanations fail. Sample mode uses scripted responses. It tests the workflow without measuring live model accuracy.

## First-time setup

Install Git and clone the repository once for either workflow.

```sh
git clone https://github.com/spectre729/info-5940-final.git
cd info-5940-final
```

For the [Sample Demo](#sample-demo-for-graders), skip the test setup below.

### Run the tests

Install uv and run these commands on Linux (CI uses Ubuntu 24.04). The storage tests require POSIX filesystem permissions.

```sh
uv sync --locked --python 3.12
uv run --locked pytest
uv run --locked pip-audit --local
```

For a focused [P3 evaluation](tests/fixtures/p3-evaluation.md), run `uv run --locked pytest -q tests/integration/test_p3_discovery.py tests/integration/test_b5_profile_handoff.py tests/integration/test_bullet_review.py tests/property/test_bullet_arrangement.py`. Synthetic tests need no provider credentials.

## Sample Demo for graders

On Windows, macOS or Linux, install and start Docker with Linux containers and Compose. Install `mkcert` for local HTTPS. Follow the [TLS setup](aidlc-docs/construction/job-application-agent/code/docker-live-demo.md#team-quick-start) to create a trusted certificate for 127.0.0.1. In an external `demo.env`, set `DEMO_TLS_CERT` and `DEMO_TLS_KEY` to absolute PEM file paths. Replace `/absolute/path/demo.env` in both commands with your file¡¯s absolute path and run from the repository root.

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml up --build -d
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo token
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
