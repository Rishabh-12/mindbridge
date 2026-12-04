"""
IBM watsonx Orchestrate adapter for MindBridge AI.

LIVE mode  : set IBM_WATSONX_ORCHESTRATE_URL, IBM_WATSONX_ORCHESTRATE_API_KEY,
             and IBM_WATSONX_ORCHESTRATE_AGENT_ID in your environment (or a .env
             file you source before starting the server).  The agent must already
             exist in your Orchestrate instance; this adapter only calls it.

DEMO mode  : when any of those three variables are absent, every public function
             raises IBMNotConfigured so the caller can fall back to the local demo
             response.  No network traffic is generated and no credentials are
             required.

Security notes
--------------
* Never commit a .env file or any secret to version control.
* The adapter reads from os.environ; it never hard-codes or logs credentials.
* Responses from IBM are returned verbatim; they are not cached or stored.
"""

import json
import os
import urllib.error
import urllib.request
from typing import Optional

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class IBMNotConfigured(RuntimeError):
    """Raised when required IBM environment variables are absent."""

class IBMRequestError(RuntimeError):
    """Raised when the IBM API returns a non-2xx HTTP status."""

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_REQUIRED_ENV = (
    "IBM_WATSONX_ORCHESTRATE_URL",
    "IBM_WATSONX_ORCHESTRATE_API_KEY",
    "IBM_WATSONX_ORCHESTRATE_AGENT_ID",
)


def _check_config(env: Optional[dict] = None) -> dict:
    """
    Return a dict of the three required env vars or raise IBMNotConfigured.

    Parameters
    ----------
    env : optional dict-like; defaults to os.environ.  Accepts a plain dict
          so callers (and tests) can inject values without touching the process
          environment.
    """
    source = env if env is not None else os.environ
    missing = [k for k in _REQUIRED_ENV if not source.get(k)]
    if missing:
        raise IBMNotConfigured(
            "IBM watsonx Orchestrate is not configured; missing environment "
            "variable(s): " + ", ".join(missing)
        )
    return {k: source[k] for k in _REQUIRED_ENV}


def _build_orchestrate_request(cfg: dict, message: str, context: dict) -> urllib.request.Request:
    """
    Build a urllib Request for the Orchestrate agent chat endpoint.

    The endpoint path follows the watsonx Orchestrate REST API:
      POST {base_url}/v1/agents/{agent_id}/chat
    with an Authorization header containing the API key.

    IBM documentation reference:
      https://www.ibm.com/docs/en/watsonx/watson-orchestrate/current?topic=api-chat
    """
    base_url = cfg["IBM_WATSONX_ORCHESTRATE_URL"].rstrip("/")
    agent_id = cfg["IBM_WATSONX_ORCHESTRATE_AGENT_ID"]
    url = f"{base_url}/v1/agents/{agent_id}/chat"

    payload = json.dumps({
        "input": message,
        "context": context,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['IBM_WATSONX_ORCHESTRATE_API_KEY']}",
            "Accept": "application/json",
        },
    )
    return req


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def require_orchestrate_configuration(env: Optional[dict] = None) -> None:
    """
    Raise IBMNotConfigured if the three required env vars are absent.

    Use this in test suites or startup checks.
    """
    _check_config(env)


def is_configured(env: Optional[dict] = None) -> bool:
    """Return True if all required env vars are present, False otherwise."""
    try:
        _check_config(env)
        return True
    except IBMNotConfigured:
        return False


def call_orchestrate(message: str, context: Optional[dict] = None, env: Optional[dict] = None) -> dict:
    """
    Send a chat message to the configured IBM watsonx Orchestrate agent.

    Parameters
    ----------
    message : str   – the user's text.
    context : dict  – optional extra context (e.g. {'role': 'distress_context'}).
    env     : dict  – optional env override for testing.

    Returns
    -------
    dict with at minimum:
        'reply'       : str   – agent reply text
        'safety_cue'  : bool  – True if the agent flagged a safety concern
        'source'      : str   – 'ibm_orchestrate'
        'agent_id'    : str   – which agent responded
        'raw'         : dict  – the full IBM response payload

    Raises
    ------
    IBMNotConfigured  – credentials absent.
    IBMRequestError   – non-2xx HTTP response from IBM.
    """
    cfg = _check_config(env)
    ctx = context or {}
    req = _build_orchestrate_request(cfg, message, ctx)

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        raise IBMRequestError(
            f"IBM Orchestrate returned HTTP {exc.code}: {body[:200]}"
        ) from exc
    except urllib.error.URLError as exc:
        raise IBMRequestError(f"IBM Orchestrate network error: {exc.reason}") from exc

    # Normalise the response.  The Orchestrate chat API places the reply text
    # in raw["output"] or raw["result"]["text"] depending on agent type.
    reply_text = (
        raw.get("output")
        or (raw.get("result") or {}).get("text")
        or raw.get("message")
        or ""
    )
    safety_cue = bool(raw.get("safety_cue") or raw.get("escalate"))

    return {
        "reply": reply_text,
        "safety_cue": safety_cue,
        "source": "ibm_orchestrate",
        "agent_id": cfg["IBM_WATSONX_ORCHESTRATE_AGENT_ID"],
        "raw": raw,
    }
