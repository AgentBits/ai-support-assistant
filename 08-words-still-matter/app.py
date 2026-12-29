"""Blue Kite Shoes support assistant, as it stands at the end of video 8.

It searches the chunks and vectors that index.py saved in a LanceDB table (the vectordb/ folder).
For each question it finds chunks by meaning, by keywords, or both (SEARCH_MODE), puts them in the prompt
with the instructions, rules and examples, and streams the model's reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
"""
import json
import os
import pathlib
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import lancedb
from lancedb.rerankers import RRFReranker

from index import DB_PATH, TABLE, embed

HERE = pathlib.Path(__file__).parent
# Settings you can change without editing this file (see README, "Settings").
# Any service that speaks the OpenAI-style chat API works: Ollama on your computer (the default) or a provider.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "llama3.2")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
PORT = int(os.environ.get("PORT", "8200"))
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0"))
TOP_CHUNKS = int(os.environ.get("TOP_CHUNKS", "5"))      # how many chunks go into the prompt
SEARCH_MODE = os.environ.get("SEARCH_MODE", "hybrid")     # meaning, keyword or hybrid (both)


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


table = None   # the LanceDB table, opened when the app starts


def retrieve(question, k=TOP_CHUNKS):
    """Retrieval, three ways:
    meaning: the closest vectors (score = cosine similarity);
    keyword: the chunks that share the question's words, scored with BM25 (rare words count more);
    hybrid:  both lists, merged by rank with reciprocal rank fusion (score = RRF)."""
    if SEARCH_MODE == "keyword":
        rows = table.search(question, query_type="fts").limit(k).to_list()
        return [(row["_score"], row["chunk"], row["text"]) for row in rows]
    if SEARCH_MODE == "hybrid":
        search = table.search(query_type="hybrid").vector(embed([question])[0]).text(question)
        rows = search.rerank(RRFReranker()).limit(k).to_list()
        return [(row["_relevance_score"], row["chunk"], row["text"]) for row in rows]
    rows = table.search(embed([question])[0]).distance_type("cosine").limit(k).to_list()
    return [(1 - row["_distance"], row["chunk"], row["text"]) for row in rows]


def prompt_for(question):
    """The system prompt: instructions, the retrieved chunks, then the rules (after them), examples."""
    found = retrieve(question)
    print("retrieved:", ", ".join(f"{name} ({score:.3g})" for score, name, _ in found), flush=True)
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
    table = lancedb.connect(DB_PATH).open_table(TABLE)   # no embedding at start: the vectors are saved
    print(f"Opened table '{TABLE}' with {table.count_rows()} chunks · search: {SEARCH_MODE}")
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
