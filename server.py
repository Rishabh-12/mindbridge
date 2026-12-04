"""Small local demo server. Chat requests are stateless and never forwarded."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json

ROOT = Path(__file__).parent


def demo_reply(message):
    text = message.strip()
    if not text:
        return {"reply": "I'm here with you. What would feel helpful to talk about?", "safety_cue": False}
    terms = ("kill myself", "suicide", "end my life", "hurt myself", "self harm", "don't want to live", "do not want to live")
    cue = any(term in text.lower() for term in terms)
    if cue:
        return {"reply": "I'm sorry this feels so heavy. I can't assess your safety, but you deserve support from a person right now. If you may act on these thoughts or are in immediate danger, contact your local emergency number or go to an emergency department. If you can, move near someone you trust and tell them plainly that you need help. This demo is not monitored and cannot contact help for you.", "safety_cue": True}
    return {"reply": "Thank you for sharing that with me. I can listen, help you sort through one small next step, or offer a grounding exercise. What would feel most useful right now?", "safety_cue": False}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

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
            message = payload.get("message", "")
            if not isinstance(message, str):
                self.send_error(400)
                return
            raw = json.dumps(demo_reply(message)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
        except (ValueError, json.JSONDecodeError):
            self.send_error(400)


if __name__ == "__main__":
    print("MindBridge demo: http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
