"""Secure server-side runtime adapter for IBM watsonx Orchestrate."""

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional


class IBMNotConfigured(RuntimeError):
    """Raised when required IBM environment variables are absent."""


class IBMRequestError(RuntimeError):
    """Raised when an IBM authentication or runtime request fails."""


_REQUIRED_ENV = (
    "IBM_WATSONX_ORCHESTRATE_URL",
    "IBM_WATSONX_ORCHESTRATE_API_KEY",
    "IBM_WATSONX_ORCHESTRATE_AGENT_ID",
)
_TOKEN_CACHE = {"key_hash": None, "token": None, "expires_at": 0.0}
_TOKEN_LOCK = threading.Lock()


def _check_config(env: Optional[dict] = None) -> dict:
    source = env if env is not None else os.environ
    missing = [key for key in _REQUIRED_ENV if not source.get(key)]
    if missing:
        raise IBMNotConfigured(
            "IBM watsonx Orchestrate is not configured; missing environment variable(s): "
            + ", ".join(missing)
        )
    return {key: source[key] for key in _REQUIRED_ENV}


def require_orchestrate_configuration(env: Optional[dict] = None) -> None:
    """Raise IBMNotConfigured unless all required values are present."""
    _check_config(env)


def is_configured(env: Optional[dict] = None) -> bool:
    """Return whether the required IBM settings exist; this does not verify them."""
    try:
        _check_config(env)
        return True
    except IBMNotConfigured:
        return False


def _request_iam_token(api_key: str) -> str:
    """Exchange an IBM Cloud API key for a short-lived IAM bearer token."""
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    now = time.monotonic()
    with _TOKEN_LOCK:
        if (
            _TOKEN_CACHE["key_hash"] == key_hash
            and _TOKEN_CACHE["token"]
            and now < _TOKEN_CACHE["expires_at"] - 60
        ):
            return _TOKEN_CACHE["token"]

        form = urllib.parse.urlencode({
            "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
            "apikey": api_key,
        }).encode("ascii")
        request = urllib.request.Request(
            "https://iam.cloud.ibm.com/identity/token",
            data=form,
            method="POST",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
            raise IBMRequestError("IBM IAM token exchange failed.") from exc

        if not isinstance(result, dict) or not result.get("access_token"):
            raise IBMRequestError("IBM IAM did not return an access token.")
        expires_in = int(result.get("expires_in", 3600))
        _TOKEN_CACHE.update(
            key_hash=key_hash,
            token=result["access_token"],
            expires_at=now + max(expires_in, 60),
        )
        return result["access_token"]


def _build_orchestrate_request(
    cfg: dict, message: str, context: dict, access_token: str
) -> urllib.request.Request:
    """Build the OpenAI-compatible watsonx Orchestrate chat request."""
    base = cfg["IBM_WATSONX_ORCHESTRATE_URL"].rstrip("/")
    api_base = base if base.endswith("/api/v1") else base + "/api/v1"
    agent_id = urllib.parse.quote(cfg["IBM_WATSONX_ORCHESTRATE_AGENT_ID"], safe="")
    url = f"{api_base}/orchestrate/{agent_id}/chat/completions"
    payload = json.dumps({
        "messages": [{"role": "user", "content": message}],
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    thread_id = (context or {}).get("thread_id")
    if isinstance(thread_id, str) and thread_id:
        headers["X-IBM-THREAD-ID"] = thread_id
    return urllib.request.Request(url, data=payload, method="POST", headers=headers)


def call_orchestrate(
    message: str, context: Optional[dict] = None, env: Optional[dict] = None
) -> dict:
    """Call one dedicated Orchestrate agent using server-side credentials."""
    cfg = _check_config(env)
    token = _request_iam_token(cfg["IBM_WATSONX_ORCHESTRATE_API_KEY"])
    request = _build_orchestrate_request(cfg, message, context or {}, token)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        raise IBMRequestError("IBM watsonx Orchestrate request failed.") from exc

    choices = raw.get("choices") or [] if isinstance(raw, dict) else []
    first_message = (choices[0].get("message") or {}) if choices else {}
    content = first_message.get("content", "")
    if isinstance(content, list):
        reply = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    else:
        reply = content if isinstance(content, str) else ""
    if not reply:
        raise IBMRequestError("IBM watsonx Orchestrate returned no chat text.")
    return {
        "reply": reply,
        "safety_cue": False,
        "source": "ibm_orchestrate",
        "agent_id": cfg["IBM_WATSONX_ORCHESTRATE_AGENT_ID"],
        "thread_id": raw.get("thread_id"),
    }
