"""Blue Kite Shoes support assistant, as it stands at the end of video 2. Python only, no packages.

It sends the customer's message to a model on this computer (Ollama) and streams the reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
The system prompt is built from three files: instructions.md, rules.md and examples.md.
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
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0"))
MODEL_URL = OLLAMA_URL + "/api/chat"
def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def prompt_for(options):
    """The system prompt: what the model reads before the customer's message."""
    return read("instructions.md") + "\n\nShop rules:\n" + read("rules.md") + "\n\n" + read("examples.md") + "\n"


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
                "options": {"temperature": TEMPERATURE, "seed": int(options.get("seed", 2))},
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
