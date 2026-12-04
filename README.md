# MindBridge AI

MindBridge is a privacy-conscious mental wellness awareness prototype for college students and young adults. It offers supportive conversation, optional mood check-ins and journaling, local trend summaries, source-attributed wellness information, and human-support guidance.

> **Not clinical care.** MindBridge does not diagnose, predict suicide, monitor users, or replace a licensed professional. Its keyword safety cue is not a clinical risk assessment. If someone may be in immediate danger, call local emergency services or a trusted person now.

## Project submission files

- [`yourproblemstatement.pdf`](yourproblemstatement.pdf) — project problem statement, proposed solution, architecture, safety boundaries, and implementation status.
- [`projectpresentation.pptx`](projectpresentation.pptx) — editable project overview presentation.
- [`docs/mindbridge-cover-illustration.png`](docs/mindbridge-cover-illustration.png) — original illustration used on the presentation cover.

The submission materials describe IBM watsonx Orchestrate and IBM Granite as the intended AI path. The dedicated agent, credentials, and public cloud deployment are still unconfigured and are not represented as live.

---

## Quick start (demo mode — no credentials needed)

Requires **Python 3.10 or newer**. No third-party packages required.

```bash
python server.py
```

Open <http://127.0.0.1:8000>.  
The server prints `MindBridge — local demo (IBM not configured)` to confirm demo mode.

---

## What works right now

| Feature | Status |
|---|---|
| Responsive wellness dashboard | ✅ Live |
| Mood check-in (1–5 scale, trigger chips) | ✅ Live — stored in browser `localStorage` only |
| Optional journal (up to 2 000 chars) | ✅ Live — browser only |
| Local trend summary with SVG sparkline | ✅ Live — 14-entry window |
| Supportive chat with safety-first routing | ✅ Live — demo mode |
| Source-attributed awareness panel | ✅ Live — 15 curated entries |
| Four-layer chat routing pipeline | ✅ Live — safety → distress → RAG → conversation |
| Safety keyword screen | ✅ Live — `safety_check` layer; **not** a clinical assessment |
| Distress context routing | ✅ Live — `distress_check` layer; **not** a diagnosis |
| Awareness RAG via `/api/awareness` | ✅ Live — keyword-matched knowledge base |
| IBM watsonx Orchestrate adapter | ✅ Code ready — not connected (see IBM setup below) |
| Grounding practice carousel (5 exercises) | ✅ Live |
| Human-support link (findahelpline.com) | ✅ Live — verify for your region before deployment |
| Automated checks | GitHub Actions runs the Python suite and JavaScript syntax check |

---

## IBM watsonx Orchestrate setup (optional — live mode)

The browser demo stays local by default. A per-message consent checkbox can
allow ordinary conversation text to reach a configured IBM agent. Safety,
distress, and awareness routes are checked locally first and are never sent to
IBM by this demo. If configuration is missing or an IBM request fails, the
server falls back to a local response.

### Prerequisites

1. An active **IBM watsonx Orchestrate** instance (Trial or paid).
2. A **dedicated MindBridge agent** created in your Orchestrate workspace.  
   Do **not** repurpose the existing `nutra` agent.
3. The agent's ID and your instance URL from the Orchestrate settings page.
4. An **IBM Cloud IAM API key** (or service ID key) with access to the instance.
   The server exchanges it for a short-lived IAM token; it never sends the key
   to the browser. Keep it in a secure deployment secret store.

### Configuration

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
# Edit .env — do NOT commit it
```

Then source it before starting the server:

```bash
# Linux / macOS
set -a && source .env && set +a && python server.py

# Windows PowerShell
Get-Content .env | ForEach-Object { if ($_ -match "^(\w+)=(.*)$") { [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2]) } }; python server.py
```

The server startup line changes to `MindBridge — IBM watsonx Orchestrate` when configured correctly.

### IBM model selection

The dedicated Orchestrate agent must be configured with an available **IBM
Granite model** in your instance. Select a model shown as available in the IBM
workspace; do not use Groq or another external provider. The adapter passes a
single user message and an optional conversation thread ID.

### Deploying the web app on IBM Cloud Code Engine

The repository includes a `Dockerfile` for the Python web server. In the IBM
Cloud console, open Code Engine, select or create a project, create an
application from source, and use this public repository on its `main` branch.
Code Engine detects the `Dockerfile`; deploy the app with its public endpoint
enabled if you want a public demo. Add the three `IBM_WATSONX_ORCHESTRATE_*`
values through Code Engine's secret-backed environment variables, then redeploy.
Do not add credentials to GitHub or paste them into the source files.

Review the Code Engine project, registry, resource, and quota/cost details
before creating or deploying cloud resources. The resulting IBM URL is not
available until Code Engine finishes deployment and reports the app as Ready.

### Verifying the connection

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
     -H "Content-Type: application/json" \
     -d '{"message": "Hello", "allow_remote": true}'
```

A successful IBM response includes `"source": "ibm_orchestrate"` in the JSON.
This is a manual verification step; the current project has no IBM credentials or deployed agent, so no successful live response is claimed.

> **Security reminder:** Never commit `.env`, API keys, screenshots of credentials, or logs that contain credentials to any repository.

---

## Architecture

```text
Browser UI (vanilla HTML / CSS / JS)
 ├─ localStorage: opt-in check-ins (up to 90), journal text
 ├─ /api/awareness (GET): keyword-matched knowledge-base snippets
 └─ /api/chat (POST): safety-first routing
        │
        ├─ Local safety → distress → awareness/RAG (always first)
        ├─ IBM watsonx Orchestrate (only ordinary chat with per-message consent)
        │    └─ IBM Granite model selected in the dedicated agent
        │
        └─ Local demo fallback (always available)
             Layer 1: safety_check    — keyword screen → human support guidance
             Layer 2: distress_check  — distress terms → attributed snippet + offer
             Layer 3: awareness_rag   — topic matching → knowledge-base snippet
             Layer 4: conversation    — supportive fallback reply
```

### Seven-agent responsibilities (Orchestrate design)

| Agent | Responsibility |
|---|---|
| `conversation` | Empathetic, non-clinical conversation and clarification |
| `awareness` | Retrieve and cite approved awareness information |
| `distress_context` | Identify language warranting extra care; never diagnose or predict |
| `emotional_trends` | Summarise user-consented check-ins over time |
| `prevention` | Offer optional, low-risk coping and wellness practices |
| `safety` | Prioritise immediate supportive guidance and user-led escalation |
| `human_support` | Show verified local support options; help users reach a trusted person |

Safety routing must always take precedence. See `agents/architecture.json` for the deployment design.

---

## Knowledge base

`knowledge/awareness.json` contains 15 entries across categories:  
grounding, coping, self-care, connection, academic, sleep, anxiety, loss, awareness, safety.

Each entry has: `id`, `category`, `title`, `body`, `source`, `source_url`, `tags`.  
Sources include SAMHSA, Harvard Health, APA, NHS, WHO, Mayo Clinic, ADAA, Mental Health Foundation (UK), National Sleep Foundation, Greater Good Science Center.

Helpline numbers are **not** hard-coded. The safety entry links to [findahelpline.com](https://findahelpline.com/) which maintains a verified, location-aware directory. You must verify this link works for your users' region before deployment.

---

## Privacy and safety

- No account, analytics, or remote AI call unless a user opts in for an ordinary chat message and IBM is configured.
- Journal and mood data are entirely in the user's browser `localStorage`. They are never sent to the server.
- The chat endpoint processes one message at a time and stores nothing.
- Access logs are suppressed to avoid recording user query strings.
- Do not enter identifying or highly sensitive information on a shared device.
- **Before any real-world deployment:** add informed consent, data retention controls, secure storage, security/abuse testing, qualified clinical and safety review, and a verified regional support directory.

---

## Tests

```bash
python -m unittest discover -s tests
```

The suite covers safety and distress routing, local awareness matching, consent gating, IBM request configuration, knowledge-base integrity, trend calculations, and privacy boundaries. GitHub Actions runs the checks on pushes and pull requests.

---

## Configuration reference

| Variable | Required for IBM mode | Description |
|---|---|---|
| `IBM_WATSONX_ORCHESTRATE_URL` | Yes | Your Orchestrate instance base URL |
| `IBM_WATSONX_ORCHESTRATE_API_KEY` | Yes | Orchestrate API key (keep secret) |
| `IBM_WATSONX_ORCHESTRATE_AGENT_ID` | Yes | ID of your dedicated MindBridge agent |
| `IBM_WATSONX_MODEL_ID` | No | Model configured inside Orchestrate (not read by adapter) |
| `IBM_WATSONX_PROJECT_ID` | No | Project ID if needed for Orchestrate flows |
| `IBM_LANGFLOW_FLOW_URL` | No | Only if a visual Langflow RAG workflow is deployed |
| `PORT` | No | Server port (default 8000) |
| `HOST` | No | Bind address (local default `127.0.0.1`; container default `0.0.0.0`) |

---

## Limitations and remaining setup

- **IBM connection is not verified end-to-end.** The adapter uses the IBM IAM token flow and the documented Orchestrate chat-completions route, but no live request has been made. Create a dedicated MindBridge agent, configure an IBM Granite model, provide the agent ID and secret-backed environment values, and run the smoke test.
- **Helpline numbers must be verified** for your users' region before deployment. The current safety entry links to `findahelpline.com` only.
- **No clinical review has occurred.** This prototype has not been reviewed by a mental health professional. It must not be used as a substitute for clinical care.
- Consent is a one-message browser choice for ordinary chat. It is not a substitute for formal informed consent, privacy review, data retention controls, or clinical/safety review before real-world use.
- The hosted URL and IBM connection still need to be deployed and verified in the user's IBM Cloud account.
