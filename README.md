# MindBridge AI

MindBridge is a privacy-conscious mental wellness awareness prototype for college students and young adults. It offers supportive conversation, optional mood check-ins and journaling, personal trend summaries, and practical wellness ideas.

> **Not clinical care:** MindBridge does not diagnose, predict suicide, monitor users, or replace a licensed professional. Its demo responses and local keyword safety cue are not a clinical assessment. If someone may be in immediate danger, contact local emergency services or a trusted person now.

## Run locally

Requires Python 3.10 or newer. No third-party packages are needed.

```powershell
python server.py
```

Open <http://127.0.0.1:8000>. Mood entries and journal text are stored in this browser's local storage. Use **Clear my data** to remove them. The demo chat is stateless and does not send text to a remote service.

## What works in this prototype

- Responsive dashboard with a supportive chat, mood check-ins, and optional journal.
- Local-only trend summaries and user-entered stressor patterns.
- Grounded awareness snippets curated in `knowledge/awareness.json`.
- A conservative keyword safety cue that offers user-led human-support steps. It is not a risk score and cannot establish safety.
- Explicit service adapter boundaries for future IBM watsonx Orchestrate and IBM Models configuration.

## IBM technology integration status

**Not connected or verified.** This version does not call IBM services. `agents/architecture.json` describes seven specialized responsibilities and their intended Orchestrate coordination. `ibm_adapter.py` refuses to run without configuration and is only an integration boundary; no IBM endpoint, credential, agent deployment, or model is included. IBM Langflow is optional for designing a visual flow and is not required by this local demo. Do not place secrets in source control.

To configure a future IBM connection, copy `.env.example` to `.env` and provide values from your IBM deployment. The placeholder adapter currently reports that it is unconfigured; it does not claim to implement a live API call.

## Architecture

```text
Browser UI (vanilla HTML/CSS/JS)
 ├─ Local browser storage: opt-in check-ins and journal
 ├─ Local awareness snippets: curated JSON, with source links
 └─ Demo chat API: stateless, deterministic support response
        │
        └─ Future adapter boundary (not connected)
             IBM watsonx Orchestrate → specialized agents
             IBM Models → language understanding and summaries
             Optional IBM Langflow → visual RAG/workflow design
```

The seven proposed agent responsibilities are conversation, awareness retrieval, distress-context review, longitudinal trends, prevention suggestions, safety workflow, and human support. Safety routing is intended to take precedence over generated content. Distress context is for supportive routing only, never diagnosis or prediction.

## Privacy and safety

- No account, analytics, or external AI calls in the demo.
- Journal and mood data are optional and remain in the current browser profile unless the user clears them.
- Avoid entering identifying or highly sensitive information on shared devices.
- The prototype is not staffed or monitored. Human-support links must be verified for the user's location before deployment.
- Before real-world use, add informed consent, retention controls, secure storage, abuse testing, qualified clinical/safety review, and a verified regional support directory.

## Checks

Run the included standard-library tests with `python -m unittest discover -s tests`. The tests cover the stateless demo API and IBM adapter configuration boundary.

## Configuration

See `.env.example`. Environment values are placeholders only and are not loaded by the demo server.
