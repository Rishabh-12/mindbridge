# MindBridge AI

MindBridge is a privacy-conscious mental wellness awareness prototype for college students and young adults. It offers supportive conversation, optional mood check-ins and journaling, local trend summaries, source-attributed wellness information, and human-support guidance.

> **Not clinical care.** MindBridge does not diagnose, predict suicide, monitor users, or replace a licensed professional. Its keyword safety cue is not a clinical risk assessment. If someone may be in immediate danger, call local emergency services or a trusted person now.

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
| Test suite — 66 tests | ✅ All passing |

---

## IBM watsonx Orchestrate setup (optional — live mode)

When all three environment variables below are set, `server.py` automatically
delegates chat requests to IBM watsonx Orchestrate instead of the local demo.
On any error it falls back to demo mode transparently.

### Prerequisites

1. An active **IBM watsonx Orchestrate** instance (Trial or paid).
2. A **dedicated MindBridge agent** created in your Orchestrate workspace.  
   Do **not** repurpose the existing `nutra` agent.
3. The agent's ID and your instance URL from the Orchestrate settings page.
4. An **Orchestrate API key** from the IBM Cloud IAM page (never from source control).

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

The Orchestrate agent must be configured with an **IBM model** (e.g., `ibm/granite-13b-chat-v2`).
Do **not** route through Groq or any external provider. The model is selected inside Orchestrate — the adapter passes only the user message and context dict.

### Verifying the connection

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
     -H "Content-Type: application/json" \
     -d '{"message": "Hello"}'
```

A successful IBM response includes `"source": "ibm_orchestrate"` in the JSON.

> **Security reminder:** Never commit `.env`, API keys, screenshots of credentials, or logs that contain credentials to any repository.

---

## Architecture

```text
Browser UI (vanilla HTML / CSS / JS)
 ├─ localStorage: opt-in check-ins (up to 90), journal text
 ├─ /api/awareness (GET): keyword-matched knowledge-base snippets
 └─ /api/chat (POST): safety-first routing
        │
        ├─ IBM watsonx Orchestrate (when configured)
        │    └─ IBM Model (Granite or similar — set in Orchestrate)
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

- No account, analytics, or remote AI call in demo mode.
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

66 tests covering safety routing, distress routing, RAG matching, full pipeline priority, IBM adapter configuration and auth, knowledge-base integrity, trend calculation, privacy boundaries, and search scoring. All pass.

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

---

## Limitations and remaining setup

- **IBM connection is not verified end-to-end.** The adapter code is complete and correct per the documented Orchestrate REST API, but no live request has been made. You must create a dedicated MindBridge agent in Orchestrate, obtain its ID, and test with real credentials.
- **Helpline numbers must be verified** for your users' region before deployment. The current safety entry links to `findahelpline.com` only.
- **No clinical review has occurred.** This prototype has not been reviewed by a mental health professional. It must not be used as a substitute for clinical care.
- **No consent or retention UI** exists for a live service. Add these before exposing to real users.
- The Orchestrate adapter normalises the response format from two known Orchestrate reply shapes (`output` and `result.text`). Verify against your specific agent's output format during integration testing.
