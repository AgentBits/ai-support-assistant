"""Blue Kite Shoes support assistant, as it stands at the end of video 4. Python only, no packages.

It reads the clean documents in docs/ (made from the shop's web pages and PDFs by ingest.py).
For each question it finds the documents that match the question's words (retrieval), puts them in the prompt
with the instructions, rules and examples, and streams the model's reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
"""
import json
import os
import pathlib
import re
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = pathlib.Path(__file__).parent
# Settings you can change without editing this file (see README, "Settings").
# Any service that speaks the OpenAI-style chat API works: Ollama on your computer (the default) or a provider.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "llama3.2")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
PORT = int(os.environ.get("PORT", "8200"))
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0"))
TOP_PAGES = int(os.environ.get("TOP_PAGES", "2"))   # 2 pages; you can change it later

COMMON = set("a an and are can do does for from have how i if in is it its long me my of on or our the their them they this to was what when where which who will with you your".split())


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in COMMON}


def load(path):
    """A document from docs/: its metadata above the --- line, its text below. The model sees the title and the text."""
    meta, _, text = path.read_text(encoding="utf-8").partition("\n---\n")
    info = dict(line.split(": ", 1) for line in meta.splitlines() if ": " in line)
    return info["source"], info["title"] + "\n" + text.strip()


PAGES = [load(p) for p in sorted((HERE / "docs").glob("*.md"))]


def retrieve(question, k=TOP_PAGES):
    """Retrieval: score every document by how many of the question's words it contains, keep the best k."""
    asked = words(question)
    scored = [(len(asked & words(text)), name, text) for name, text in PAGES]
    scored.sort(key=lambda s: -s[0])
    return [(name, text) for score, name, text in scored[:k] if score > 0]


def prompt_for(question):
    """The system prompt: instructions, the retrieved help pages, then the rules (after the pages), examples."""
    found = retrieve(question)
    print("retrieved:", ", ".join(name for name, _ in found) or "nothing", flush=True)
    pages = "\n\n".join(text for _, text in found) or "(no matching help pages)"
    return (read("instructions.md") + "\n\nHelp pages:\n" + pages
            + "\n\nShop rules:\n" + read("rules.md") + "\n\n" + read("examples.md") + "\n")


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
        body = {"model": options.get("model", LLM_MODEL), "stream": True, "temperature": TEMPERATURE,
                "seed": int(options.get("seed", 2)),
                "messages": [{"role": "system", "content": prompt_for(messages[-1]["content"])}, *messages]}
        headers = {"Content-Type": "application/json"}
        if LLM_API_KEY:
            headers["Authorization"] = "Bearer " + LLM_API_KEY
        request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        with urllib.request.urlopen(request, timeout=300) as reply:
            for line in reply:
                line = line.decode().strip()
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                piece = json.loads(line[6:])["choices"][0]["delta"].get("content") or ""
                self.wfile.write(piece.encode())
                self.wfile.flush()


if __name__ == "__main__":
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
