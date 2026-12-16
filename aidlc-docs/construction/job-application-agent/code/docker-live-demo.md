# Docker live demo

The Compose demo presents public listings against the sample resume or a resume uploaded for the current session. Use Sample Search to rehearse. The Ashby overlay supports repeated manual Live Search with local Match Insights. The Adzuna and USAJOBS overlays allow one live search and up to two Gemini requests per enrolled allowance when the sample profile is active. This setup keeps a separate audit receipt journal, but its Docker volumes share the Docker host's storage. Use the native launcher and deployment drill for private-data recovery evidence.

## Team quick start

Use a checkout that includes `docker/demo/ashby.yaml` and the [Jordan Park sample resume](output/pdf/ashby-demo-resume.pdf). Run the commands from the repository root. Keep your own `.env` in the repository root locally. Use a separate `demo.env` for the Compose file paths. The basic Ashby run needs only the public board and the local HTTPS certificate. Model keys are used only when you explicitly set up a model trial.

### 1. Start Docker

- **macOS** — Install and start Docker Desktop for your Mac. [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/)
- **Windows** — Install and start Docker Desktop with the WSL 2 backend and Linux containers. Use PowerShell in the checkout for the commands below. [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- **Linux** — Install and start Docker Engine and the Compose plugin. [Docker Engine](https://docs.docker.com/engine/install/) · [Compose plugin](https://docs.docker.com/compose/install/linux/)

Both commands should succeed before you continue:

```text
docker version
docker compose version
```

### 2. Prepare local HTTPS

Install `mkcert` using the instructions for your OS. `mkcert -install` installs a local development CA so your browser can validate the demo certificate. Each teammate generates their own certificate for `127.0.0.1`. Keep the certificate and private key outside the checkout. [mkcert installation](https://github.com/FiloSottile/mkcert#installation)

**macOS or Linux**

```sh
demoDir="$HOME/.config/info-5940-job-agent/docker-demo"
mkdir -p "$demoDir"
chmod 700 "$demoDir"
mkcert -install
mkcert -cert-file "$demoDir/localhost.pem" -key-file "$demoDir/localhost-key.pem" 127.0.0.1
demoEnv="$demoDir/demo.env"
printf "DEMO_TLS_CERT='%s'\nDEMO_TLS_KEY='%s'\n" "$demoDir/localhost.pem" "$demoDir/localhost-key.pem" > "$demoEnv"
```

**Windows PowerShell**

```powershell
$demoDir = Join-Path $HOME ".info-5940-demo"
New-Item -ItemType Directory -Force -Path $demoDir | Out-Null
mkcert -install
mkcert -cert-file "$demoDir/localhost.pem" -key-file "$demoDir/localhost-key.pem" 127.0.0.1
$demoEnv = Join-Path $demoDir "demo.env"
$forwardPath = $demoDir.Replace('\', '/')
[System.IO.File]::WriteAllLines($demoEnv, [string[]] @(
  "DEMO_TLS_CERT='$forwardPath/localhost.pem'",
  "DEMO_TLS_KEY='$forwardPath/localhost-key.pem'"
), [System.Text.UTF8Encoding]::new($false))
```

The following commands use `$demoEnv` from your terminal session. If you open a new terminal, set it to the absolute path of the file you just created.

### 3. Run Ashby Live Search

Start the app and receiver, then run the binding command. Copy the printed digest into `YOUR_BINDING` in the approval command. Do this once for a fresh installation. The receiver keeps the board enrollment and results across restarts.

```text
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml up --build -d
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo binding
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml exec -T receiver /opt/job-agent/.venv/bin/python -m app.docker_demo approve --binding YOUR_BINDING --hours 1
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo provision
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml restart app
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo token
```

Open [the local demo](https://127.0.0.1:8443) and enter the token within two minutes. In **Discover**, leave the filters blank and confirm **Live Search** to load up to 25 public Ashby listings. In **Resume and profile**, review the fixed Jordan Park excerpts. The PDF is the reference resume for the walkthrough and can be opened alongside the demo. The full app has the PDF upload flow.

Repeat **Live Search** with different title or location filters to see other listings. Open any result or saved job and select **Match Insights** to see shared skills and citations, or a message when the demo resume and listing have no confirmed overlap.

If Docker reports that a secret file cannot be read, check Docker Desktop file sharing. For a standard Linux Engine, the non-root app uses UID 10001. If needed, grant that UID read access to the demo key with `setfacl -m u:10001:r "$demoDir/localhost-key.pem"` and retain the private host directory. If port 8443 is occupied, stop the service currently using it before starting the demo. Use the browser's normal TLS certificate validation.

On a later start, run `up -d` with the same Compose files and get a new token. The saved Ashby results are available without enrolling again. Stop with:

```text
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml stop
```

### 4. Search across employers

Add the Greenhouse and Adzuna search overlays after completing the Ashby quick start. **Discover** shows the latest results from all configured sources in one list. The dropdown beside the results search box defaults to **All sources**. Select a provider there to filter the listings. **Live search provider** selects which source the next confirmation refreshes. Greenhouse queries the public boards for River AI, Coefficient, Proton, and Ketryx. Adzuna searches across US employers. All sources show local Match Insights from the Jordan Park resume, and **Saved jobs** shows decisions across sources.

For Greenhouse only, omit the final overlay and enroll just `greenhouse`. To add Adzuna, copy your own `ADZUNA_APP_ID` and `ADZUNA_API_KEY` values into private one-line files named `adzuna_app_id` and `adzuna_api_key` under `DEMO_PROVIDER_DIR` in your external `demo.env`. Use an Adzuna account eligible for the evaluation. `DEMO_ADZUNA_MAX_REQUESTS` defaults to 3. Set the count appropriate to your account before enrolling. The count is pinned to the local enrollment. [Adzuna API terms](https://developer.adzuna.com/docs/terms_of_service)

Use the same Compose project and TLS files as the Ashby quick start. Set `$demoEnv` to the external Compose env file as shown above.

```text
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/greenhouse.yaml -f docker/demo/adzuna-search.yaml up --build -d
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/greenhouse.yaml -f docker/demo/adzuna-search.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo binding --source greenhouse
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/greenhouse.yaml -f docker/demo/adzuna-search.yaml exec -T receiver /opt/job-agent/.venv/bin/python -m app.docker_demo approve --source greenhouse --binding YOUR_GREENHOUSE_BINDING
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/greenhouse.yaml -f docker/demo/adzuna-search.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo provision --source greenhouse
```

Replace `YOUR_GREENHOUSE_BINDING` with the binding command's output. For Adzuna, repeat the binding, approval, and provisioning commands with `--source adzuna-search` and its own binding. Add `--hours 24` to the Adzuna approval command if the demo needs more than the default hour. Enroll each source once, restart the app with the same overlays, and obtain a new sign-in token using the quick-start command with those overlays.

In **Discover**, select a source, enter **Product Engineer**, and confirm **Live Search**. Open a job to see **Match Insights**. Greenhouse filters on this device. Adzuna receives the search terms and returns excerpts that can contain fewer skill details than the full ad. Use terms such as **TypeScript** to narrow Adzuna toward software roles. Each search displays up to 25 cards. [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html#list-jobs) · [Adzuna search API](https://developer.adzuna.com/docs/search)

### 5. Use a resume for this session

Open **Resume and profile**, choose a text-based PDF or UTF-8 TXT file up to 5 MiB, and select **Preview resume**. Review the excerpts and select **Use this resume** to activate it. Switch between **Sample profile** and **My resume** under **Profile used for matching**. Match Insights uses the selection immediately on existing results. Keep using the same signed-in session if you refresh or open another tab.

The demo keeps the upload and selection in app memory. Sign-out, expiry, a new sign-in, or restarting Docker clears both and returns to the sample. Existing public listings and saved job decisions stay available. Resume excerpts are used for local matching and are never sent to job or model providers.

### 6. Demonstrate the model workflows

Open **Model replay** in the top navigation. The walkthrough uses synthetic model responses and a fictional reporting analyst listing. It works without credentials or job-provider requests. Use **Replay claim extraction** to review the source excerpts, correct or reject a claim, and confirm. Next, replay the fit explanation and open both citations. The listing requires Tableau experience and leaves work authorization unknown. **Replay a rejected response** shows what happens when validation rejects an invented claim ID. Replay a bullet arrangement, reject it, then replay it again and accept the order. The original confirmed wording stays visible.

An optional **Live model explanation** panel is available with `docker/demo/replay-openai.yaml`. Add that overlay to every Compose command for the chosen setup and provide your private `openai_api_key` file as described below. After the operator approves one paid attempt, run the demo CLI's `binding --source replay-openai` in the app container, `approve --source replay-openai --binding YOUR_REPLAY_BINDING` in the receiver container, and `provision --source replay-openai` in the app container. Use the same invocation and interpreter as for Greenhouse enrollment. Restart the app with that overlay. On **Model replay**, select **Request live explanation** and confirm to send one request. The request uses the fixed fictional input. The walkthrough and uploaded resumes stay local, and failures leave the synthetic replay and listing available.

### 7. Optional Terra Match Insights

For a separately approved paid run, take only the value of `OPENAI_API_KEY` from your own `.env` and place it in a private one-line file named `openai_api_key` outside the checkout. The file contains the key itself, without quotes or the variable name. Add `DEMO_PROVIDER_DIR` with the absolute path to that private directory to `demo.env`. Compose mounts that single file for the trial service. Follow [Ashby Match Insights](#ashby-match-insights) after the board import. A fresh checkout gets its own local ledger and starts with the imported listings.

**Verification.** A fresh Docker project on Apple Silicon macOS passed local HTTPS sign-in and showed the Jordan Park profile and 25 live Ashby listings. Its checkout contained a separate test `.env`. The app received no model key and the ledger recorded one Ashby request and zero model calls. Windows and Linux setup commands await a teammate run.

## Start with fixtures

Use Docker with Linux containers and Docker Compose. Run the commands from the repository root. Prepare a PEM certificate trusted by your browser for `127.0.0.1` and its matching key. Keep both outside the checkout. If using development TLS, each teammate can generate a pair for their own computer with [mkcert](https://github.com/FiloSottile/mkcert). Use a personal directory accessible to Docker Desktop file sharing.

Create a file such as `/absolute/path/demo.env` outside the checkout containing only file paths and non-secret settings. For Windows paths use forward slashes such as `C:/Users/you/private-demo/localhost.pem`.

```dotenv
DEMO_TLS_CERT=/absolute/path/localhost.pem
DEMO_TLS_KEY=/absolute/path/localhost-key.pem
```

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml up --build -d
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo token
```

Open `https://127.0.0.1:8443` in the browser and enter the one-time token within two minutes. In Discover, choose **Sample Search**. The token command can issue another token after a session ends or a code expires. Use the browser's normal certificate validation.

If startup reports that TLS is unavailable, check the certificate and key paths and permissions. The app runs as container UID 10001. Compose file-backed secrets keep the mounted file's ownership and permissions. On a Linux host, if the current key is unreadable to that UID, use a separate demo copy owned by UID 10001 or grant that UID file access. Keep the host directory private. Apply the same rule to the provider secret files if the live binding command cannot read them.

## Enroll an approved live allowance

Obtain the provider account owner's approval for one source request and up to two Gemini attempts and confirm provider access, cost limits, and permitted data use. Existing Windows allocations retain their own ledgers. The Docker ledger is local to one installation and job source. Coordinate shared keys through the provider account owner.

Use one source overlay alongside `compose.yaml`. The commands below use `usajobs.yaml`. Put the USAJOBS API key, the email registered with USAJOBS, and the Gemini key into private files named `usajobs_api_key`, `usajobs_email`, and `gemini_api_key`. For an approved Adzuna allowance, use `live.yaml` instead and provide `adzuna_app_id`, `adzuna_api_key`, and `gemini_api_key`. Each file contains one value. Switching overlays preserves the original source's ledger. Add these lines to the external env file with the provider directory and approved Gemini model.

```dotenv
DEMO_PROVIDER_DIR=/absolute/path/provider-files
DEMO_GEMINI_MODEL=gemini-3.5-flash-lite
```

For the live commands, use both Compose files. Start the app and get the installation's credential binding. This is a digest for the operator and does not disclose the API keys.

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml up -d
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo binding
```

After the operator approves the account and allowance, replace `YOUR_BINDING` with the digest from the previous command. The one-hour allowance starts at approval. `--hours` accepts 1 through 24.

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml exec -T receiver /opt/job-agent/.venv/bin/python -m app.docker_demo approve --binding YOUR_BINDING --hours 1
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo provision
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml restart app
```

Get a fresh token using the same command as in fixture mode, with both Compose files. Select **Live Search** and review the confirmation before sending. Failed and uncertain requests count. Restarts preserve the ledger and receiver journal. The allowance locks after its single run or expiry. Receiver loss or mismatched history blocks live use. If a step fails midway, keep both volumes and record the failure for the operator.

Stop with `docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml stop`. Use the live overlay too if it was enabled. Keep the named volumes when removing or rebuilding containers so the journal and usage history survive.

## Inspect Gemini failures

Run `docker logs --tail 100 info5940-demo-app-1`. A line with `stage=provider_http http_status=503` records a 503 returned by Gemini. `response_envelope` records an unreadable Gemini response. `output_schema` records returned model text that failed the application's schema. `evidence_validation` records a match that the app could not ground in the listing or candidate evidence.

Use the operation ID to correlate a `Model request failed` line with its corresponding `Review fit unavailable` entry and fit slot. These entries carry only diagnostic codes and generated identifiers. Check the allowance summary before arranging another manual run.

## Compare GPT-6.1 Terra with the saved USAJOBS run

The OpenAI trial uses the saved, receipt-verified USAJOBS report. It sends only the fictional candidate's claims and recognized skill labels from up to two listings. It uses the Responses API with 512 maximum output tokens per attempt and retains a separate report and receipt chain. Each run requires a separately approved allowance for the billable OpenAI attempts.

Stage `openai_api_key` in the private provider files directory. Use the USAJOBS Compose overlay and add the OpenAI overlay. Keep the existing app and receiver running.

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/usajobs.yaml -f docker/demo/openai.yaml run --rm --no-deps -T openai-trial binding
```

After approval, pass that digest to the receiver's `approve-openai --binding YOUR_BINDING --hours 1` action. Use `provision` and then `run` in place of `binding` to initialize the trial and execute it once. Use `result` to read the saved comparison. Reading it uses the protected receipts and makes no provider requests.

## Ashby public board demo

Use `ashby.yaml` as the source overlay with the base Compose file. The run uses the TLS certificate pair from the fixture setup. It reads the public board without mounting provider credentials. The default board is Ashby. To select another employer before enrollment, set `DEMO_ASHBY_BOARD` to its board slug and `DEMO_ASHBY_COMPANY` to its display name in the external Compose env file.

```sh
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/ashby.yaml up --build -d
docker compose --env-file /absolute/path/demo.env -f docker/demo/compose.yaml -f docker/demo/ashby.yaml exec -T app /opt/job-agent/.venv/bin/python -m app.docker_demo binding
```

Follow the Ashby enrollment commands in the quick start. Each confirmed search fetches the board once and filters up to 25 results locally. Ashby does not publish a quota for this public endpoint. The demo keeps the previous results if a refresh fails and surfaces HTTP 429 without an automatic retry. Board enrollment persists across restarts. [Ashby public job posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)

The [fictional Jordan Park resume](output/pdf/ashby-demo-resume.pdf) is tailored for [Senior Product Engineer - Americas](https://jobs.ashbyhq.com/Ashby/751768c6-8d97-4e91-a57d-6b85ce4b5a37). The Ashby Docker review uses fixed excerpts from this resume. Use the PDF in the full app's resume-import workflow.

### Ashby Match Insights

The Terra trial uses the verified saved Ashby report, up to two attempts, and a separate allowance from the USAJOBS comparison. It sends the approved fictional claim excerpts and recognized technical labels. The original Ashby listings and saved decisions remain in the board store.

The default **Match Insights** panel shows exact terms found locally in both the resume and listing, with citations to both sources. It explicitly reports when there is no confirmed overlap. A verified Terra explanation can appear on cards from the exact snapshot it evaluated. New fit failure logs include an allowlisted `evidence_rule` when a specific evidence check rejects the response.

Use `compose.yaml`, `ashby.yaml`, and `openai.yaml` together for the trial commands. Print the trial binding, then replace `YOUR_TRIAL_BINDING` in the receiver command after the separate paid allowance is approved.

```text
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/openai.yaml run --rm --no-deps -T openai-trial binding --source ashby
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/openai.yaml exec -T receiver /opt/job-agent/.venv/bin/python -m app.docker_demo approve-ashby-openai --binding YOUR_TRIAL_BINDING --hours 1
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/openai.yaml run --rm --no-deps -T openai-trial provision --source ashby
docker compose --env-file "$demoEnv" -f docker/demo/compose.yaml -f docker/demo/ashby.yaml -f docker/demo/openai.yaml run --rm --no-deps -T openai-trial run --source ashby
```

Refresh Discover and select an evaluated job to open **Match insights**. The browser reads the verified trial results from a read-only mount. Viewing cards makes no provider requests.
