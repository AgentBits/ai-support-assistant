"""Blue Kite Shoes support assistant, as it stands at the end of video 1. Python only, no packages.

It sends the customer's message to a model on this computer (Ollama) and streams the reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
Add ?rules=1 to the address to give the model the shop's rules (rules.md): that is the fix from the video.
"""
import json
import os
import pathlib
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = pathlib.Path(__file__).parent
# Settings you can change without editing this file (see README, "Settings").
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("MODEL", "llama3.2")
PORT = int(os.environ.get("PORT", "8200"))
MODEL_URL = OLLAMA_URL + "/api/chat"
ASK = ("You are the customer support assistant of Blue Kite Shoes, an online shoe shop. "
       "Answer the customer in one short sentence.")


def prompt_for(options):
    """What the model reads before the customer's message."""
    text = ASK
    if "rules" in options:
        text += "\n\nUse only these shop rules.\n" + (HERE / "rules.md").read_text(encoding="utf-8")
    return text


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if urlparse(self.path).path != "/":
            return self.send_error(404)
        page = (HERE / "page.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self):
        options = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        messages = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        body = {"model": options.get("model", MODEL), "stream": True,
                "options": {"temperature": 0.3, "seed": int(options.get("seed", 2))},
                "messages": [{"role": "system", "content": prompt_for(options)}, *messages]}
        request = urllib.request.Request(MODEL_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        with urllib.request.urlopen(request, timeout=300) as reply:
            for line in reply:
                self.wfile.write(json.loads(line)["message"]["content"].encode())
                self.wfile.flush()


if __name__ == "__main__":
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
