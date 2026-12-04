"""
MindBridge local server.

Endpoints
---------
GET  /              — serve index.html
GET  /api/awareness — search the local knowledge base
POST /api/chat      — supportive chat with safety-first routing

Chat routing (demo mode)
------------------------
Every request passes through these layers in order:

  1. safety_check   – keyword scan for language suggesting immediate danger.
                      Returns a human-support response and sets safety_cue=True.
                      Safety routing always takes precedence.

  2. distress_check – keyword scan for signs of significant distress without
                      an immediate safety cue.  Surfaces a gentle awareness
                      snippet and an offer of support.  NOT a diagnosis.

  3. awareness_rag  – keyword matching against knowledge/awareness.json.
                      Returns a grounded snippet with source attribution.

  4. conversation   – fallback supportive response.

IBM mode
--------
When IBM_WATSONX_ORCHESTRATE_URL, IBM_WATSONX_ORCHESTRATE_API_KEY, and
IBM_WATSONX_ORCHESTRATE_AGENT_ID are all set in the environment, the server
delegates to IBM watsonx Orchestrate.  On any IBM error it falls back to the
local demo with a note in the response metadata.

Privacy
-------
No request text, chat content, or journal data is logged to disk.
Mood check-in data never leaves the browser (stored in localStorage).
"""

import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
KNOWLEDGE_PATH = ROOT / "knowledge" / "awareness.json"

# ---------------------------------------------------------------------------
# Knowledge base loader
# ---------------------------------------------------------------------------

def _load_knowledge():
    try:
        with open(KNOWLEDGE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return []


_KNOWLEDGE = _load_knowledge()


# ---------------------------------------------------------------------------
# Safety layer — ALWAYS checked first; not a clinical assessment
# ---------------------------------------------------------------------------

_SAFETY_TERMS = (
    "kill myself", "killing myself",
    "suicide", "suicidal",
    "end my life", "ending my life",
    "take my life",
    "hurt myself", "hurting myself",
    "self harm", "self-harm",
    "don't want to live", "do not want to live",
    "want to die", "wanting to die",
    "no reason to live",
)

_SAFETY_REPLY = (
    "I'm glad you reached out, and I want to take what you said seriously. "
    "I can't assess your safety — I'm a demo, not a person, and I'm not monitored. "
    "If you may act on these thoughts or are in immediate danger, please contact "
    "your local emergency number now, or go to your nearest emergency department. "
    "If you can, move near someone you trust and tell them plainly that you need help. "
    "You can also find a helpline in your country at findahelpline.com. "
    "Please reach out to a person — you deserve real support."
)


def safety_check(text: str) -> dict | None:
    """Return a safety response dict if safety terms are detected, else None.

    This is a conservative keyword screen, NOT a clinical risk assessment
    or suicide prediction. It must never be described as one.
    """
    lower = text.lower()
    if any(term in lower for term in _SAFETY_TERMS):
        return {
            "reply": _SAFETY_REPLY,
            "safety_cue": True,
            "agent": "safety",
            "source": "demo",
        }
    return None


# ---------------------------------------------------------------------------
# Distress context layer — supportive routing, never diagnostic
# ---------------------------------------------------------------------------

_DISTRESS_TERMS = (
    "can't cope", "cannot cope", "falling apart", "breaking down",
    "can't go on", "cannot go on", "overwhelmed", "hopeless", "helpless",
    "worthless", "nothing matters", "empty inside", "numb",
    "so alone", "completely alone", "no one cares", "nobody cares",
    "exhausted", "burnt out", "burnout", "burned out",
    "panic attack", "panicking", "can't breathe", "cant breathe",
    "depressed", "depression", "anxiety is", "so anxious",
)

_DISTRESS_REPLY_TEMPLATE = (
    "It sounds like things are feeling really heavy right now. "
    "What you're going through matters, and you don't have to manage it alone. "
    "{snippet}"
    " When you're ready, talking to someone you trust or a qualified professional "
    "can help — you don't need to be in crisis to ask for support. "
    "If at any point you feel unsafe, please reach out to a person or emergency service."
)


def distress_check(text: str) -> dict | None:
    """Return a distress-aware response if distress terms are found, else None.

    Surfaces a knowledge-base snippet with attribution.
    NOT a diagnosis; NOT a risk score.
    """
    lower = text.lower()
    if not any(term in lower for term in _DISTRESS_TERMS):
        return None
    # Choose the 'professional support' snippet or first available
    snippet_obj = next(
        (k for k in _KNOWLEDGE if k.get("id") == "professional-support"),
        _KNOWLEDGE[0] if _KNOWLEDGE else None,
    )
    snippet_text = ""
    source_note = ""
    if snippet_obj:
        snippet_text = snippet_obj.get("body", "")
        src = snippet_obj.get("source", "")
        url = snippet_obj.get("source_url", "")
        source_note = f"{src} {url}".strip()
    return {
        "reply": _DISTRESS_REPLY_TEMPLATE.format(snippet=snippet_text),
        "safety_cue": False,
        "agent": "distress_context",
        "source": "demo",
        "awareness": {
            "title": snippet_obj.get("title", "") if snippet_obj else "",
            "source": source_note,
            "source_url": snippet_obj.get("source_url", "") if snippet_obj else "",
        } if snippet_obj else None,
    }


# ---------------------------------------------------------------------------
# Awareness RAG — keyword matching against knowledge base
# ---------------------------------------------------------------------------

_TOPIC_MAP = {
    "grounding":    ["grounding", "ground", "overwhelm", "panic", "anxious", "calm"],
    "breathing":    ["breath", "breathe", "breathing"],
    "academic":     ["exam", "study", "assignment", "university", "college", "academic", "lecture", "thesis"],
    "sleep":        ["sleep", "insomnia", "tired", "exhausted", "rest"],
    "connection":   ["lonely", "loneliness", "alone", "friend", "social", "isolated"],
    "anger":        ["angry", "anger", "furious", "rage", "frustrated"],
    "grief":        ["grief", "loss", "bereavement", "died", "death", "missing someone"],
    "coping":       ["cope", "coping", "manage", "stress"],
    "self-care":    ["self-care", "water", "food", "eat", "nutrition", "wellness"],
    "professional": ["therapist", "counsellor", "counselor", "psychologist", "professional help"],
}


def awareness_rag(text: str) -> dict | None:
    """Return a knowledge-base snippet matched to the message topic.

    Returns None if no relevant snippet is found.
    Includes source attribution in the response.
    """
    lower = text.lower()
    matched_tags: list[str] = []
    for tag, keywords in _TOPIC_MAP.items():
        if any(kw in lower for kw in keywords):
            matched_tags.append(tag)

    if not matched_tags:
        return None

    # Score each knowledge entry by how many matched tags it covers
    best = None
    best_score = 0
    for entry in _KNOWLEDGE:
        entry_tags = set(entry.get("tags", []) + [entry.get("category", "")])
        score = len(entry_tags & set(matched_tags))
        if score > best_score:
            best_score = score
            best = entry

    if not best:
        return None

    src = best.get("source", "")
    url = best.get("source_url", "")
    source_line = f" ({src})" if src else ""
    return {
        "reply": (
            f"{best['body']}{source_line} — This is general wellness information, "
            "not personal advice or clinical care. If this feels useful, great; "
            "if not, we can try something else."
        ),
        "safety_cue": False,
        "agent": "awareness",
        "source": "demo",
        "awareness": {
            "title": best.get("title", ""),
            "source": src,
            "source_url": url,
        },
    }


# ---------------------------------------------------------------------------
# Conversation fallback
# ---------------------------------------------------------------------------

_FALLBACK_REPLIES = [
    "Thank you for sharing that with me. I can listen, help you find one small next step, or offer a grounding practice. What would feel most useful right now?",
    "I hear you. Sometimes just putting words to what's going on is a helpful first step. Would you like to keep talking, try a quick grounding exercise, or find out about support options?",
    "That sounds like a lot to carry. I'm here with you. If it would help, I can offer a small wellness idea, or we can just keep talking.",
]
_fallback_idx = 0


def conversation_reply(text: str) -> dict:
    """Return a supportive fallback reply."""
    global _fallback_idx
    if not text.strip():
        return {
            "reply": "I'm here with you. What would feel helpful to talk about?",
            "safety_cue": False,
            "agent": "conversation",
            "source": "demo",
        }
    reply = _FALLBACK_REPLIES[_fallback_idx % len(_FALLBACK_REPLIES)]
    _fallback_idx += 1
    return {
        "reply": reply,
        "safety_cue": False,
        "agent": "conversation",
        "source": "demo",
    }


# ---------------------------------------------------------------------------
# Public routing function (used by server and tests)
# ---------------------------------------------------------------------------

def demo_reply(message: str) -> dict:
    """
    Route a message through the four-layer demo pipeline.

    Priority: safety → distress_context → awareness_rag → conversation.

    Returns a dict with at minimum:
        reply       : str
        safety_cue  : bool
        agent       : str  — which agent produced the reply
        source      : str  — 'demo'
    """
    return (
        safety_check(message)
        or distress_check(message)
        or awareness_rag(message)
        or conversation_reply(message)
    )


def route_chat(message: str, allow_remote: bool = False, thread_id: str = "") -> dict:
    """
    Local safety, distress, and awareness routing always runs first. Only a
    user-consented ordinary conversation may be sent to IBM watsonx Orchestrate.

    Returns the same dict shape as demo_reply, with an extra 'source' field
    indicating 'ibm_orchestrate' or 'demo'.
    """
    local_result = safety_check(message) or distress_check(message) or awareness_rag(message)
    if local_result:
        return local_result
    if allow_remote is not True:
        return conversation_reply(message)
    try:
        from ibm_adapter import IBMNotConfigured, IBMRequestError, call_orchestrate
        result = call_orchestrate(message, context={"thread_id": thread_id})
        return result
    except Exception:  # IBMNotConfigured, IBMRequestError, ImportError
        return conversation_reply(message)


# ---------------------------------------------------------------------------
# Awareness search endpoint helper
# ---------------------------------------------------------------------------

def search_awareness(query: str, limit: int = 3) -> list:
    """Return up to `limit` knowledge entries relevant to `query`."""
    lower = query.lower()
    scored = []
    for entry in _KNOWLEDGE:
        score = 0
        for word in lower.split():
            if len(word) < 3:
                continue
            if word in entry.get("title", "").lower():
                score += 3
            if word in entry.get("body", "").lower():
                score += 1
            for tag in entry.get("tags", []):
                if word in tag:
                    score += 2
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [e for _, e in scored[:limit]]


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        # Suppress default access log to avoid leaking paths / query strings.
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "http://127.0.0.1:8000")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json_response(self, data: dict | list, status: int = 200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.startswith("/api/awareness"):
            self._handle_awareness_get()
        else:
            super().do_GET()

    def _handle_awareness_get(self):
        from urllib.parse import urlparse, parse_qs
        qs = parse_qs(urlparse(self.path).query)
        query = (qs.get("q") or [""])[0][:200]
        results = search_awareness(query) if query.strip() else _KNOWLEDGE[:3]
        self._json_response({"results": results, "query": query})

    def do_POST(self):
        if self.path != "/api/chat":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 16_384:
                self.send_error(413)
                return
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                self.send_error(400)
                return
            message = payload.get("message", "")
            if not isinstance(message, str) or len(message) > 1000:
                self.send_error(400)
                return
            allow_remote = payload.get("allow_remote") is True
            thread_id = payload.get("thread_id", "")
            if not isinstance(thread_id, str) or len(thread_id) > 200:
                self.send_error(400)
                return
            result = route_chat(message, allow_remote=allow_remote, thread_id=thread_id)
            # Strip internal-only keys before sending to client
            response = {
                "reply": result.get("reply", ""),
                "safety_cue": bool(result.get("safety_cue")),
                "agent": result.get("agent", "unknown"),
                "source": result.get("source", "demo"),
            }
            if "awareness" in result and result["awareness"]:
                response["awareness"] = result["awareness"]
            if result.get("thread_id"):
                response["thread_id"] = result["thread_id"]
            self._json_response(response)
        except (ValueError, json.JSONDecodeError):
            self.send_error(400)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    # Announce demo vs IBM mode on startup
    try:
        from ibm_adapter import is_configured
        mode = "IBM watsonx Orchestrate" if is_configured() else "local demo (IBM not configured)"
    except ImportError:
        mode = "local demo"

    print(f"MindBridge — {mode}")
    print(f"Listening on {host}:{port}")
    print("Not clinical care. Not monitored. Data stays in browser.")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
