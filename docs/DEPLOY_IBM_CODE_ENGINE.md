# Deploy MindBridge on IBM Cloud Code Engine

This repository contains a Dockerfile for the Python web app. Deployment is not
automatic: it creates IBM Cloud resources and may use your account quota or
incur charges. Review the Code Engine plan, resource allocation, and account
cost details before you create the project or application.

## Deploy from the public GitHub repository

1. Sign in to IBM Cloud and open Code Engine.
2. Select an existing project or create one for MindBridge.
3. Choose **Create application** and **Build container image from source code**.
4. Enter `https://github.com/Rishabh-12/mindbridge` and branch `main`.
5. Select the Dockerfile build strategy. The app listens on port `8080` and
   binds to `0.0.0.0` inside the container.
6. Choose public endpoint visibility only if you intend to publish this demo.
7. Create/deploy the app and wait for its status to become **Ready**.
8. Open the Code Engine application URL and verify the dashboard, local
   check-ins, local journal, trends, source-backed awareness panel, and chat.

IBM documents building applications from a Git repository in the [Code Engine
source deployment guide](https://cloud.ibm.com/docs/codeengine?topic=codeengine-app-source-code).

## Configure the IBM agent

Before enabling IBM replies, create and deploy a dedicated MindBridge agent in
watsonx Orchestrate and select an IBM Granite model available in that account.
Do not modify the unrelated `nutra` agent. Add the following values to the app
through Code Engine's secret-backed environment variables:

- `IBM_WATSONX_ORCHESTRATE_URL` — the service URL, including
  `/instances/<instance-id>`; do not include `/api/v1`.
- `IBM_WATSONX_ORCHESTRATE_API_KEY` — a server-side IBM Cloud IAM API key or
  service ID key. Never put it in GitHub, browser code, or this documentation.
- `IBM_WATSONX_ORCHESTRATE_AGENT_ID` — the ID of the dedicated MindBridge
  agent.

Code Engine supports referencing secrets as application environment variables;
see IBM's [secrets guide](https://cloud.ibm.com/docs/codeengine?topic=codeengine-secret).
After setting the variables, redeploy the app so the revision receives them.

The adapter exchanges the key for a short-lived IAM token and calls the IBM
Orchestrate chat-completions API from the server. See IBM's [IAM token
documentation](https://cloud.ibm.com/docs/iam?interface=ui&topic=iam-iamtoken_from_apikey)
and the [watsonx Orchestrate runtime API
reference](https://github.com/IBM/ibm-watsonx-orchestrate-adk/blob/main/skills/wxo-builder/references/runtime-api.md).

## Verify consent and routing

- The checkbox starts unchecked. Without it, messages use the local demo.
- Safety, distress, and awareness/RAG messages are routed locally before the
  IBM adapter and are not sent to IBM by this application.
- Only ordinary chat can be sent to IBM, and only for a message submitted while
  the checkbox is selected.
- Use a non-sensitive greeting such as `Hello` for a smoke test. The chat
  response should report `source: ibm_orchestrate` on success. If it reports
  `demo`, IBM is not configured, the service did not respond, or local routing
  handled the message.
- Mood and journal data remain in browser local storage and are never included
  in the IBM request.

Do not describe the service as connected until that smoke test passes. The
current repository does not include a deployed IBM agent, IBM credentials, or
a verified cloud URL.
