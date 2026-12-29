"""Blue Kite Shoes support assistant, as it stands at the end of video 6. Python only, no packages.

It reads the clean documents in docs/ (made from the shop's web pages and PDFs by ingest.py) and cuts them into chunks.
For each question it finds the chunks closest in meaning (embeddings and similarity), puts them in the prompt
with the instructions, rules and examples, and streams the model's reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
"""
import json
import math
import os
import pathlib
import time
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
TOP_CHUNKS = int(os.environ.get("TOP_CHUNKS", "5"))      # how many chunks go into the prompt
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "80"))      # the most words in one chunk
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "20"))  # words repeated from the end of the chunk before
# The embedding model can live on a different service from the chat model; by default it is the same one.
EMBED_BASE_URL = os.environ.get("EMBED_BASE_URL", LLM_BASE_URL).rstrip("/")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
EMBED_API_KEY = os.environ.get("EMBED_API_KEY", LLM_API_KEY)


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def load(path):
    """A document from docs/: its metadata above the --- line, its text below. The model sees the title and the text."""
    meta, _, text = path.read_text(encoding="utf-8").partition("\n---\n")
    info = dict(line.split(": ", 1) for line in meta.splitlines() if ": " in line)
    return info["source"], info["title"] + "\n" + text.strip()


def chunk(source, text):
    """Cut one document into chunks: first at its headings (## lines), then any part longer than
    CHUNK_SIZE words into pieces of CHUNK_SIZE words, each starting CHUNK_OVERLAP words before the last one ended.
    Every chunk starts with the document's title and its heading, so it still makes sense on its own."""
    title, _, body = text.partition("\n")
    parts, heading, lines = [], "", []
    for line in body.splitlines() + ["## "]:   # the empty heading at the end closes the last part
        if line.startswith("## "):
            if lines:
                parts.append((heading, " ".join(lines).split()))   # the part's words, in order
            heading, lines = line[3:], []
        else:
            lines.append(line)
    chunks = []
    for heading, part_words in parts:
        step = CHUNK_SIZE - CHUNK_OVERLAP
        starts = range(0, max(len(part_words) - CHUNK_OVERLAP, 1), step) if len(part_words) > CHUNK_SIZE else [0]
        for n, start in enumerate(starts, 1):
            name = source + (" · " + heading if heading else "") + (f" · part {n}" if len(starts) > 1 else "")
            label = title + (" · " + heading if heading else "")
            chunks.append((name, label + "\n" + " ".join(part_words[start:start + CHUNK_SIZE])))
    return chunks


CHUNKS = [c for p in sorted((HERE / "docs").glob("*.md")) for c in chunk(*load(p))]


def embed(texts):
    """Embeddings: the embedding model turns each text into a vector, a list of numbers that stands for its meaning.
    Texts go in batches of 64, because some services refuse very large requests."""
    headers = {"Content-Type": "application/json"}
    if EMBED_API_KEY:
        headers["Authorization"] = "Bearer " + EMBED_API_KEY
    vectors = []
    for start in range(0, len(texts), 64):
        body = json.dumps({"model": EMBED_MODEL, "input": texts[start:start + 64]}).encode()
        request = urllib.request.Request(EMBED_BASE_URL + "/embeddings", body, headers)
        with urllib.request.urlopen(request, timeout=300) as reply:
            vectors += [item["embedding"] for item in json.load(reply)["data"]]
    return vectors


def similarity(a, b):
    """Cosine similarity of two vectors: higher = closer in meaning (only the order matters)."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


VECTORS = []   # one vector per chunk, made when the app starts


def retrieve(question, k=TOP_CHUNKS):
    """Retrieval by meaning: compare the question's vector with every chunk's vector, keep the k most similar."""
    asked = embed([question])[0]
    scored = [(similarity(asked, vector), name, text) for vector, (name, text) in zip(VECTORS, CHUNKS)]
    scored.sort(key=lambda s: -s[0])
    return scored[:k]


def prompt_for(question):
    """The system prompt: instructions, the retrieved chunks, then the rules (after them), examples."""
    found = retrieve(question)
    print("retrieved:", ", ".join(f"{name} ({score:.2f})" for score, name, _ in found), flush=True)
    pages = "\n\n".join(text for _, _, text in found)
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
    start = time.time()
    VECTORS[:] = embed([text for _, text in CHUNKS])
    print(f"Embedded {len(CHUNKS)} chunks with {EMBED_MODEL} in {time.time() - start:.1f} s")
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
