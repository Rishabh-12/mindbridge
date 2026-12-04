"""Configuration boundary for future IBM integrations; no network calls are made."""
import os


class IBMNotConfigured(RuntimeError):
    pass


def require_orchestrate_configuration(env=None):
    env = env if env is not None else os.environ
    required = ("IBM_WATSONX_ORCHESTRATE_URL", "IBM_WATSONX_ORCHESTRATE_API_KEY", "IBM_WATSONX_ORCHESTRATE_AGENT_ID")
    missing = [key for key in required if not env.get(key)]
    if missing:
        raise IBMNotConfigured("IBM watsonx Orchestrate is not configured; missing: " + ", ".join(missing))
    raise IBMNotConfigured("Credentials are present, but the IBM API adapter is intentionally not implemented or verified.")
