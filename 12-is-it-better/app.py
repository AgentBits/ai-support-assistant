"""Blue Kite Shoes support assistant, as it stands at the end of video 11.

It searches the chunks and vectors that index.py saved in a LanceDB table (the vectordb/ folder).
Before searching, it asks the chat model to rewrite a follow-up as a question that stands on its own (REWRITE),
and can search other phrasings of it (QUERIES) and a made-up answer (HYDE) as well, merging the lists.
For each question it finds candidate chunks (SEARCH_MODE), reranks them with a cross-encoder (RERANK),
drops near-duplicates (DEDUP), puts the best ones in the prompt with the instructions, rules and examples,
and streams the model's reply to a chat page.
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
"""
import json
import math
import os
import pathlib
import re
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
TEMPERATURE = os.environ.get("TEMPERATURE", "0")             # empty = leave it out of the request (some models reject it)
TOP_CHUNKS = int(os.environ.get("TOP_CHUNKS", "5"))      # how many chunks go into the prompt
SEARCH_MODE = os.environ.get("SEARCH_MODE", "hybrid")     # meaning, keyword or hybrid (both)
CANDIDATES = int(os.environ.get("CANDIDATES", "10"))      # how many chunks the search finds before reranking
RERANK = os.environ.get("RERANK", "cross-encoder")        # cross-encoder, or none
RERANK_MODEL = os.environ.get("RERANK_MODEL", "BAAI/bge-reranker-base")
DEDUP = float(os.environ.get("DEDUP", "1"))              # drop a chunk this similar to one already kept (1 = off)
REWRITE = os.environ.get("REWRITE", "chat")              # chat: rewrite a follow-up using the chat so far; whole: search the whole chat; none: the last message
QUERIES = int(os.environ.get("QUERIES", "1"))            # how many phrasings of the question to search (1 = only the question)
HYDE = os.environ.get("HYDE", "off")                     # on: also search with a made-up answer (HyDE)
CITATIONS = os.environ.get("CITATIONS", "on")            # on: numbered pages, answer.md, sources after the reply; off: video 10's prompt


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def ask_model(instructions, text):
    """One short call to the chat model, without streaming: instructions, then the text. Returns its reply."""
    body = {"model": LLM_MODEL, "stream": False, "seed": 2,
            "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": text}]}
    if TEMPERATURE:
        body["temperature"] = float(TEMPERATURE)
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = "Bearer " + LLM_API_KEY
    request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=300) as reply:
        answer = json.loads(reply.read())
    if answer.get("usage"):
        print(f"usage: {answer['usage'].get('prompt_tokens')} prompt tokens, "
              f"{answer['usage'].get('completion_tokens')} reply tokens · {LLM_MODEL} (short call)", flush=True)
    return answer["choices"][0]["message"]["content"].strip()


def search_question(messages):
    """The question search should use. The chat model already sees the whole chat, but search only gets one text.
    With REWRITE=chat, a follow-up is rewritten with the chat so far, so it says what it is about.
    With REWRITE=whole, search gets the whole chat glued together (no extra model call)."""
    question = messages[-1]["content"]
    if REWRITE not in ("chat", "whole") or len(messages) == 1:
        return question
    chat = "\n".join(("Customer: " if m["role"] == "user" else "Assistant: ") + m["content"] for m in messages)
    if REWRITE == "whole":
        return chat   # the whole chat, glued together, as one search text
    return ask_model(read("rewrite.md"), chat + "\nRewritten:")


def search_texts(question):
    """Everything we search with: the question, QUERIES - 1 other phrasings of it, and with HYDE=on a made-up answer."""
    texts = [question]
    if QUERIES > 1:
        lines = ask_model(read("phrasings.md").replace("{n}", str(QUERIES - 1)), question).splitlines()
        texts += [line.strip(" -*0123456789.") for line in lines if line.strip(" -*0123456789.")][:QUERIES - 1]
    if HYDE == "on":
        texts.append(ask_model(read("hyde.md"), question))
    return texts


def merge(lists, k):
    """Merge several result lists by rank (reciprocal rank fusion, as in video 8): a chunk scores
    1 / (60 + its rank) in each list it is in, and the scores add up. Keeps the k best."""
    scores, rows = {}, {}
    for found in lists:
        for rank, (_, name, text, vector) in enumerate(found, 1):
            scores[name] = scores.get(name, 0) + 1 / (60 + rank)
            rows[name] = (text, vector)
    best = sorted(scores, key=lambda name: -scores[name])[:k]
    return [(scores[name], name, *rows[name]) for name in best]


table = None      # the LanceDB table, opened when the app starts
reranker = None   # the cross-encoder, loaded when the app starts


def search(question, k):
    """Search, three ways. Each result: (score, chunk name, text, vector).
    meaning: the closest vectors (score = cosine similarity);
    keyword: the chunks that share the question's words, scored with BM25 (rare words count more);
    hybrid:  both lists, merged by rank with reciprocal rank fusion (score = RRF)."""
    if SEARCH_MODE == "keyword":
        rows, score = table.search(question, query_type="fts").limit(k).to_list(), lambda row: row["_score"]
    elif SEARCH_MODE == "hybrid":
        query = table.search(query_type="hybrid").vector(embed([question])[0]).text(question)
        rows, score = query.rerank(RRFReranker()).limit(k).to_list(), lambda row: row["_relevance_score"]
    else:
        rows = table.search(embed([question])[0]).distance_type("cosine").limit(k).to_list()
        score = lambda row: 1 - row["_distance"]
    return [(score(row), row["chunk"], row["text"], row["vector"]) for row in rows]


def similarity(a, b):
    """Cosine similarity of two vectors: near 1 = close in meaning."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def retrieve(question, k=TOP_CHUNKS):
    """Search with the question (and its other phrasings or made-up answer, merged), take CANDIDATES chunks,
    let the cross-encoder reread each one next to the question and score it,
    then keep the k best, skipping any chunk that is nearly the same as one already kept (DEDUP)."""
    n = CANDIDATES if RERANK == "cross-encoder" or DEDUP < 1 else k
    texts = search_texts(question)
    for extra in texts[1:]:
        print("also searched:", extra.replace("\n", " "), flush=True)
    found = search(question, n) if len(texts) == 1 else merge([search(text, n) for text in texts], n)
    if RERANK == "cross-encoder":
        scores = reranker.predict([(question, text) for _, _, text, _ in found])
        found = [(new, name, text, vector) for new, (_, name, text, vector) in sorted(zip(scores, found), key=lambda s: -s[0])]
    kept = []
    for score, name, text, vector in found:
        if DEDUP < 1 and any(similarity(vector, other[3]) >= DEDUP for other in kept):
            continue   # nearly the same as a chunk we already have
        kept.append((score, name, text, vector))
        if len(kept) == k:
            break
    return [(score, name, text) for score, name, text, _ in kept]


def prompt_for(messages):
    """The system prompt, and the chunks in it. With CITATIONS=on: answer.md, then the chunks numbered [1], [2]...
    with their page names, then the rules (cited as [R]). With CITATIONS=off: video 10's prompt."""
    question = search_question(messages)
    print("search question:", question, flush=True)
    found = retrieve(question)
    print("retrieved:", ", ".join(f"{name} ({score:.3g})" for score, name, _ in found), flush=True)
    if CITATIONS != "on":
        pages = "\n\n".join(text for _, _, text in found)
        return (read("instructions.md") + "\n\nHelp pages:\n" + pages
                + "\n\nShop rules:\n" + read("rules.md") + "\n\n" + read("examples.md") + "\n"), found
    pages = "\n\n".join(f"[{n}] {name}\n{text}" for n, (_, name, text) in enumerate(found, 1))
    return read("answer.md") + "\n\nHelp pages:\n" + pages + "\n\n[R] Shop rules:\n" + read("rules.md") + "\n", found


def sources(reply, found):
    """The pages a reply cites, by number, as a line to show under it."""
    cited = [m for m in re.findall(r"\[(\d+|R)\]", reply)]
    names = [f"[{n}] " + (found[int(n) - 1][1] if n != "R" else "shop rules") for n in dict.fromkeys(cited)
             if n == "R" or 1 <= int(n) <= len(found)]
    return "\n\nSources: " + " · ".join(names) if names else ""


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
        system, found = prompt_for(messages)
        body = {"model": options.get("model", LLM_MODEL), "stream": True, "seed": int(options.get("seed", 2)),
                "stream_options": {"include_usage": True},   # the last piece then says how many tokens it used
                "messages": [{"role": "system", "content": system}, *messages]}
        if TEMPERATURE:
            body["temperature"] = float(TEMPERATURE)
        headers = {"Content-Type": "application/json"}
        if LLM_API_KEY:
            headers["Authorization"] = "Bearer " + LLM_API_KEY
        request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        reply = ""
        with urllib.request.urlopen(request, timeout=300) as answer:
            for line in answer:
                line = line.decode().strip()
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                piece = json.loads(line[6:])
                if piece.get("usage"):
                    print(f"usage: {piece['usage'].get('prompt_tokens')} prompt tokens, "
                          f"{piece['usage'].get('completion_tokens')} reply tokens · {LLM_MODEL}", flush=True)
                if not piece.get("choices"):
                    continue
                text = piece["choices"][0]["delta"].get("content") or ""
                reply += text
                self.wfile.write(text.encode())
                self.wfile.flush()
        if CITATIONS == "on":
            self.wfile.write(sources(reply, found).encode())


if __name__ == "__main__":
    table = lancedb.connect(DB_PATH).open_table(TABLE)   # no embedding at start: the vectors are saved
    print(f"Opened table '{TABLE}' with {table.count_rows()} chunks · search: {SEARCH_MODE}")
    if RERANK == "cross-encoder":
        from sentence_transformers import CrossEncoder   # only needed when reranking
        reranker = CrossEncoder(RERANK_MODEL)
        print(f"Reranker: {RERANK_MODEL}, from the best {CANDIDATES} candidates · near-duplicates: {DEDUP}")
    print(f"Rewrite: {REWRITE} · phrasings searched: {QUERIES} · made-up answer (HyDE): {HYDE}")
    print(f"Answer model: {LLM_MODEL} · citations: {CITATIONS} · temperature: {TEMPERATURE or 'not sent'}")
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
