# Full app in Docker

This launcher runs the full browser and API services on [local HTTPS port 8444](https://127.0.0.1:8444). The restricted review demo can continue on port 8443. Use separate browser profiles if you keep both open because the two listeners share the localhost cookie scope.

## Start on macOS

Install Docker with Linux containers and the repository's locked Python environment. Use your existing native TOML for the three configured volume paths and your external Docker env file for `DEMO_TLS_CERT` and `DEMO_TLS_KEY`. The host launcher verifies three distinct unlocked encrypted APFS volumes and creates fresh sibling directories next to the native stores. The collector writes its journal to a dedicated directory on the encrypted recovery volume. On startup the app checks its own bind mounts. The separate recovery and deletion checkpoint mounts are required for backup and restore.

From the repository root:

```sh
uv run --locked python scripts/docker_full.py up --build -d
uv run --locked python scripts/docker_full.py exec -T app /opt/job-agent/.venv/bin/python -m app.docker_full token
```

If your native config or external Compose env file is elsewhere, pass `--settings PATH` or `--env-file PATH` before the Compose command. Open the URL above and enter the token within two minutes. The default configuration uses labeled synthetic model responses and sample listings with the actual profile, search, fit, and bullet review services. Import a fictional resume, confirm its claims, run **Sample Search**, open **Match Insights**, then open **Resume bullets** to review and accept an arrangement. Use **Settings** to check the last verified backup and delivery status.

Use `--live --manual-scans up --build -d` to enable GPT-6.1 Terra, Adzuna, and USAJOBS with startup and scheduled scans paused. The live app uses Terra for resume claim extraction, search planning, Match Insights, and resume bullet ordering. The Docker overlay reads the private files `openai_api_key`, `adzuna_app_id`, `adzuna_api_key`, `usajobs_api_key`, and `usajobs_email` from `DEMO_PROVIDER_DIR`. Run a fresh **Live Search** to generate results and Match Insights with the current model. Use fictional inputs for the recording. Importing a resume and using the live features can send the relevant resume or listing text to OpenAI. Keep the same flags on subsequent startup commands while you want manual searches.

To return to Gemini, add `--model-provider gemini` before the Compose command. That overlay reads `gemini_api_key` in place of `openai_api_key` and uses `DEMO_GEMINI_MODEL` from `demo.env`.

Delivery is off by default. To configure the native SMTP adapter under Docker, use `--live --smtp`, enable SMTP in the local TOML, and supply the separate `smtp_password` file if authentication is configured. In-app delivery works without it.

### Review a resume import

On **My profile**, open **Import new sources** and upload a text-bearing PDF or TXT resume. On **Review claims**, the app groups claims by recognizable section and experience headings. When it cannot identify a heading, it groups the claims by source. A wrapped bullet appears as one item when its fragments can be traced to the same source bullet. Open **View source** to check the extracted text.

Use **Accept all** to select pending, non-conflicting claims across all sources, or **Accept remaining in group** for a single group. Both preserve decisions you already made. Resolve flagged conflicts and make any individual corrections or rejections before selecting **Confirm profile**. Use **Discard draft** to return to the current profile.

### Review a job

Open a result and select **Quick summary** for a short excerpt from the listing and an overall fit label. **Match insights** contains the supporting evidence and qualifications to verify. The summary uses the saved listing and assessment, so opening it makes no model request. For results from an earlier profile, run a new scan to get a current fit assessment.

## Back up and restore into a fresh slot

The running app checks for a verified snapshot on startup and hourly. It creates a backup when none is verified or the most recent verified snapshot is at least 12 hours old. Snapshots use SQLite's consistent backup API and a signed manifest. Keep the Docker backup-integrity key from the launcher's external `docker-full` directory separately from the recovery volume.

For an offline backup and recovery drill, stop the app and leave the encrypted volumes mounted. Replace `BACKUP_ID` with the ID printed by the backup command or by `list-backups`. Choose an unused slot name beginning with `restored-`.

```sh
uv run --locked python scripts/docker_full.py stop app
uv run --locked python scripts/docker_full.py run --rm --no-deps app backup
uv run --locked python scripts/docker_full.py run --rm --no-deps app restore --backup-id BACKUP_ID --destination restored-drill
uv run --locked python scripts/docker_full.py --slot restored-drill up -d
```

Get a new sign-in token. Restore checks the independent deletion checkpoint, applies deletions recorded after the snapshot, and disables restored email consent. It requires an empty destination and preserves the previous active database. To switch back, run `up -d` with the default slot. Keep the same overlay and slot options when issuing subsequent Compose commands.

The host attestation launcher currently supports macOS APFS. Independent mounted volumes here protect against loss or corruption of one app store. They do not establish recovery from loss of the entire physical disk.
