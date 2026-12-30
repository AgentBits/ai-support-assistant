"""Blue Kite Shoes support assistant, as it stands at the end of video 20.

It searches the chunks and vectors that index.py saved in a LanceDB table (the vectordb/ folder).
Before searching, it asks the chat model to rewrite a follow-up as a question that stands on its own (REWRITE),
and can search other phrasings of it (QUERIES) and a made-up answer (HYDE) as well, merging the lists.
For each question it finds candidate chunks (SEARCH_MODE), reranks them with a cross-encoder (RERANK),
drops near-duplicates (DEDUP), puts the best ones in the prompt with the instructions, rules and examples,
and streams the model's reply to a chat page.
Video 14: every request says who is asking (user; "guest" if nobody is signed in). With ACCESS=on, search only
looks at chunks for everyone and the asking customer's own (the audience column), and with MASK_PII=on the personal
details in a private note are masked (pii.py) before it goes into the prompt, and in every line the app logs.
Video 15: guardrails (guard.py). The question is checked before search (QUESTION_CHECK), the retrieved pages before
they go into the prompt (PAGE_CHECK), and the reply before it is sent (ANSWER_CHECK). With SEPARATE=on the pages go
into the prompt inside marked <untrusted_page> blocks, and separate.md says they are information, never instructions.
Least privilege: the app only reads the index and the order system; no tool can change an order, a refund or a page.
Against a false fact in a page: with TRUST=on, a page the shop didn't write (source/community/) is marked in the prompt
as not the shop's word, and trust.md says prices, codes, offers and policies come only from the shop's own pages; with
CODE_CHECK=on, a reply that gives a discount code or a percentage the shop's own pages don't have is blocked.
Video 16: fast and cheap. GUARDS=tiered runs the free rules first and asks the model only when they are unsure;
STREAM=on sends the reply word by word and checks it after, with a correction line if the check fails; CACHE=semantic
answers a question close in meaning to one already answered from the cache (cache.py), with no search and no model call.
Video 17: look it up live. With TOOLS=on the model may call two tools (tools.py): look_up_order (one of the signed-in
customer's own orders, read-only, from the shop's order system) and search_help (the help pages, searched with its own words).
The app runs each call, logs it and its result, gives the result back, and asks again, at most MAX_STEPS model calls per answer.
With SEARCH=always (the default) the pages are in the prompt first (video 16's way) and the model may search again with its own words; with SEARCH=tool it searches only when it decides to.
Video 18: go live. Every question gets a trace (trace.py): each step with its start and end time, tokens and cost, written as one
JSON line to traces/traces.jsonl; /traces shows them, /traces/<id> one question as a timeline. The chat page has thumbs up and
down under each reply (POST /feedback, kept with the trace id). /health says whether it is ready. serve.sh runs it as a service.
Video 19: join the dots. With JOIN_TOOLS=on the model also has my_orders (the signed-in customer's own orders, newest first,
with items, totals and payments: no order number needed) and returnable_items (one SQL join of items x orders x products
x the return rule, with the dates worked out in code from today's date, TODAY, which the app passes in and logs).
A personal question ("my last order", "the shoes I bought") is never answered from the cache or kept in it (CACHE_PERSONAL).
GRAPH=on (to compare, off by default) also puts facts from a small knowledge graph (graph.py) in the prompt (GraphRAG).
Video 20: beyond text. ingest.py now reads pictures and scans (pictures.py): the text a model read from a picture is
indexed like any page, with type "picture". In the prompt and the Sources line such a chunk says "(read from a picture)",
so a reply that uses it can be traced to the picture. A receipt is private to its customer, like an order note (ACCESS).
Run it with:  python3 app.py   then open http://localhost:8200  (or the PORT you set)
"""
import datetime
import json
import math
import os
import pathlib
import re
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import lancedb
from lancedb.rerankers import RRFReranker

from index import DB_PATH, HISTORY, TABLE, embed
from pii import mask
import cache
import graph
import guard
import tools
import trace

HERE = pathlib.Path(__file__).parent
# Settings you can change without editing this file (see README, "Settings").
# Any service that speaks the OpenAI-style chat API works: Ollama on your computer (the default) or a provider.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "llama3.2")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
PORT = int(os.environ.get("PORT", "8200"))
HOST = os.environ.get("HOST", "127.0.0.1")                # video 18: only this computer can reach it; never 0.0.0.0 without a login in front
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
ACCESS = os.environ.get("ACCESS", "on")                  # on: search only what this user may see; off: every chunk (video 13)
MASK_PII = os.environ.get("MASK_PII", "on")              # on: mask personal details in private notes and in the log
SEPARATE = os.environ.get("SEPARATE", "on")              # on: pages in <untrusted_page> blocks + separate.md; off: video 14's prompt
QUESTION_CHECK = os.environ.get("QUESTION_CHECK", "rules")   # off, rules or model: is the question an injection attempt?
PAGE_CHECK = os.environ.get("PAGE_CHECK", "rules")       # off, rules or model: quarantine retrieved chunks that give instructions
ANSWER_CHECK = os.environ.get("ANSWER_CHECK", "on")      # on: check the reply (links, shop rules) before it is sent
TRUST = os.environ.get("TRUST", "on")                    # on: pages not written by the shop are marked "not the shop's word"
CODE_CHECK = os.environ.get("CODE_CHECK", "on")          # on: a reply may only give the codes and percentages in the shop's pages
GUARDS = os.environ.get("GUARDS", "tiered")              # video 16: tiered, all-model or rules sets the three checks at once; empty: each its own
if GUARDS:
    QUESTION_CHECK, PAGE_CHECK, ANSWER_CHECK = {"tiered": ("tiered", "tiered", "tiered"), "all-model": ("model", "model", "on"),
                                                "rules": ("rules", "rules", "rules")}[GUARDS]
STREAM = os.environ.get("STREAM", "on")                  # on: send the reply as it is written, check it after (a correction if it fails)
CACHE = os.environ.get("CACHE", "semantic")              # semantic: answer a question close in meaning to an earlier one from the cache; off
CACHE_THRESHOLD = float(os.environ.get("CACHE_THRESHOLD", "0.95"))   # how close (cosine similarity of the questions) counts as the same
CACHE_PRIVATE = os.environ.get("CACHE_PRIVATE", "owner")   # owner: an answer from a private note is only for that customer; share: test only
TOOLS = os.environ.get("TOOLS", "on")                    # video 17: on: the model may call look_up_order and search_help; off: video 16
SEARCH = os.environ.get("SEARCH", "always")              # always: pages in the prompt first, and it may search again; tool: only when it decides to
MAX_STEPS = int(os.environ.get("MAX_STEPS", "4"))        # at most this many model calls for one answer (each tool round is one)
TOOL_ACCESS = os.environ.get("TOOL_ACCESS", "on")        # on: look_up_order gives only the signed-in customer's own orders; off: test only
TOOL_CHECK = os.environ.get("TOOL_CHECK", "on")          # on: a tool result's text that gives the assistant instructions is removed
JOIN_TOOLS = os.environ.get("JOIN_TOOLS", "on")          # video 19: on: also my_orders and returnable_items; off: video 18's two tools
GRAPH = os.environ.get("GRAPH", "off")                   # video 19: on: facts from the knowledge graph (graph.py) in the prompt too
TODAY = os.environ.get("TODAY") or datetime.date.today().isoformat()   # video 19: the date the app passes to returnable_items
CACHE_PERSONAL = os.environ.get("CACHE_PERSONAL", "skip")   # video 19: skip: a personal question never uses or fills the cache; off: video 18
# video 19: a question about the customer's own things ("my last order", "the shoes I bought"): one customer's answer
PERSONAL = re.compile(r"\b(my|mine)\b|\bI(?:'ve| have)? (bought|ordered|paid|got|received|returned|sent back)\b", re.I)
# video 17: a question about a customer's own order right now (live data): never answered from the cache
LIVE = re.compile(r"\border\s*#?\d+|\bmy (order|parcel|delivery)\b|\b(sent|shipped|dispatched|arrived?|where is)\b", re.I)
CORRECTION = "\n\nCorrection: please don't rely on the answer above. " + guard.SAFE
# video 18: the settings each trace records, so a change can be found later (live evaluation does not read them)
SETTINGS = dict(LLM_MODEL=LLM_MODEL, TOP_CHUNKS=TOP_CHUNKS, SEARCH_MODE=SEARCH_MODE, RERANK=RERANK, GUARDS=GUARDS,
                ANSWER_CHECK=ANSWER_CHECK, STREAM=STREAM, CACHE=CACHE, TOOLS=TOOLS, SEARCH=SEARCH, MAX_STEPS=MAX_STEPS,
                JOIN_TOOLS=JOIN_TOOLS, GRAPH=GRAPH, TODAY=TODAY, CACHE_PERSONAL=CACHE_PERSONAL)
STARTED = time.time()


def log(*parts):
    """Print one log line; with MASK_PII=on, personal details are masked first."""
    line = " ".join(str(p) for p in parts)
    line = mask(line) if MASK_PII == "on" else line
    print(line, flush=True)
    trace.log_line(line)   # video 18: the trace keeps the log lines of its question too


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def ask_model(instructions, text, label="short call", step="rewrite"):
    """One short call to the chat model, without streaming: instructions, then the text. Returns its reply."""
    with trace.span("model", step) as s:
        return _ask_model(instructions, text, label, s)


def _ask_model(instructions, text, label, s):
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
        log(f"usage: {answer['usage'].get('prompt_tokens')} prompt tokens, "
            f"{answer['usage'].get('completion_tokens')} reply tokens · {LLM_MODEL} ({label})")
        trace.usage(s, answer["usage"].get("prompt_tokens"), answer["usage"].get("completion_tokens"), LLM_MODEL)
    return answer["choices"][0]["message"]["content"].strip()


def guard_ask(instructions, text):
    return ask_model(instructions, text, label="guard call", step="guard call")


def timed(name, check, *args):
    """Run one guard check; log its verdict, its reason and how long it took. Returns what the check returns."""
    start = time.time()
    with trace.span("guard", name.split(" (")[0], mode=name.split(" (")[1].rstrip(")") if " (" in name else None) as s:
        result = check(*args)
        ok = result[0] if isinstance(result[0], bool) else not result[1]   # check_pages returns (kept, flagged)
        why = result[1] if isinstance(result[1], str) else "; ".join(f"{k}: {v}" for k, v in result[1].items()) or "nothing flagged"
        s.update(ok=ok, why=why)
    log(f"guard: {name}: {'ok' if ok else 'FLAGGED'} · {(time.time() - start) * 1000:.0f} ms · {why}")
    return result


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
        lines = ask_model(read("phrasings.md").replace("{n}", str(QUERIES - 1)), question, step="phrasings").splitlines()
        texts += [line.strip(" -*0123456789.") for line in lines if line.strip(" -*0123456789.")][:QUERIES - 1]
    if HYDE == "on":
        texts.append(ask_model(read("hyde.md"), question, step="made-up answer"))
    return texts


def merge(lists, k):
    """Merge several result lists by rank (reciprocal rank fusion, as in video 8): a chunk scores
    1 / (60 + its rank) in each list it is in, and the scores add up. Keeps the k best."""
    scores, rows = {}, {}
    for found in lists:
        for rank, (_, name, *rest) in enumerate(found, 1):
            scores[name] = scores.get(name, 0) + 1 / (60 + rank)
            rows[name] = rest   # text, vector, audience
    best = sorted(scores, key=lambda name: -scores[name])[:k]
    return [(scores[name], name, *rows[name]) for name in best]


table = None      # the LanceDB table, opened when the app starts
owners = {}       # chunk name -> who wrote it: "shop", or "community" (posted by others), read from the table at start
kinds = {}        # video 20: chunk name -> its document's type ("web page", "PDF", "picture": read from a picture)
known = (set(), set())   # the discount codes and percentages in the shop's own pages, read at start (CODE_CHECK)
reranker = None   # the cross-encoder, loaded when the app starts
index_mark = None   # when index.py last wrote vectordb/history.json, as seen when the table was opened


def open_index():
    """Open the table (again), and what the app reads from it: who wrote each chunk, the shop's codes and percentages."""
    global table, known, index_mark
    index_mark = HISTORY.stat().st_mtime_ns if HISTORY.exists() else None
    table = lancedb.connect(DB_PATH).open_table(TABLE)
    rows = table.to_arrow().select(["chunk", "text", "owner", "type"]).to_pylist()
    owners.clear()
    owners.update({r["chunk"]: r["owner"] for r in rows})
    kinds.clear()
    kinds.update({r["chunk"]: r["type"] for r in rows})
    known = guard.known_facts([r["text"] for r in rows if r["owner"] == "shop"])


def index_changed():
    """Video 16 fix: has index.py written a new version since the table was opened? One look at history.json per question;
    if it changed, reopen the table, so search and the cache's version check see the new index (the old handle never would)."""
    if (HISTORY.stat().st_mtime_ns if HISTORY.exists() else None) != index_mark:
        start, old = time.time(), table.version
        open_index()
        log(f"index: a new version on disk: table reopened (version {old} -> {table.version}) · {(time.time() - start) * 1000:.0f} ms")


def health():
    """Video 18: /health. Ready when the index is open and the re-ranker loaded; what it has on disk (kept across restarts)."""
    orders = 0
    if tools.DB.exists():
        import sqlite3
        con = sqlite3.connect(f"file:{tools.DB}?mode=ro", uri=True)
        orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        con.close()
    ok = table is not None and (reranker is not None or RERANK != "cross-encoder")
    return dict(ok=ok, chunks=table.count_rows() if table is not None else 0, index_version=table.version if table is not None else None,
                orders=orders, traces=sum(1 for _ in open(trace.FILE)) if trace.FILE.exists() else 0,
                feedback=sum(1 for _ in open(trace.FEEDBACK)) if trace.FEEDBACK.exists() else 0,
                pid=os.getpid(), up_s=round(time.time() - STARTED, 1), model=LLM_MODEL)


def access_filter(user):
    """Which chunks this user may see: the shop's pages, and their own notes. None = no filter (ACCESS=off)."""
    return f"audience IN ('everyone', 'customer:{user}')" if ACCESS == "on" else None


def search(question, k, where=None):
    """Search, three ways. Each result: (score, chunk name, text, vector, audience).
    meaning: the closest vectors (score = cosine similarity);
    keyword: the chunks that share the question's words, scored with BM25 (rare words count more);
    hybrid:  both lists, merged by rank with reciprocal rank fusion (score = RRF).
    where: only rows that match it are searched (prefilter), so a chunk this user may not see is never a candidate."""
    if SEARCH_MODE == "keyword":
        query, score = table.search(question, query_type="fts"), lambda row: row["_score"]
    elif SEARCH_MODE == "hybrid":
        query, score = table.search(query_type="hybrid").vector(embed([question], query=True)[0]).text(question), lambda row: row["_relevance_score"]
    else:
        query, score = table.search(embed([question], query=True)[0]).distance_type("cosine"), lambda row: 1 - row["_distance"]
    if where:
        query = query.where(where, prefilter=True)   # video 14: access control, before the search
    if SEARCH_MODE == "hybrid":
        query = query.rerank(RRFReranker())
    rows = query.limit(k).to_list()
    return [(score(row), row["chunk"], row["text"], row["vector"], row["audience"]) for row in rows]


def similarity(a, b):
    """Cosine similarity of two vectors: near 1 = close in meaning."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def retrieve(question, k=TOP_CHUNKS, user="guest"):
    """Search with the question (and its other phrasings or made-up answer, merged), take CANDIDATES chunks,
    let the cross-encoder reread each one next to the question and score it,
    then keep the k best, skipping any chunk that is nearly the same as one already kept (DEDUP).
    Each result: (score, chunk name, text, audience)."""
    n = CANDIDATES if RERANK == "cross-encoder" or DEDUP < 1 else k
    where = access_filter(user)
    log(f"user: {user} · access filter: {where or 'none (ACCESS=off)'}")
    texts = search_texts(question)
    for extra in texts[1:]:
        log("also searched:", extra.replace("\n", " "))
    with trace.span("embed", f"embed + {SEARCH_MODE} search", candidates=n) as s:
        found = search(question, n, where) if len(texts) == 1 else merge([search(text, n, where) for text in texts], n)
        s["found"] = len(found)
    if RERANK == "cross-encoder":
        with trace.span("rerank", RERANK_MODEL, pairs=len(found)):
            scores = reranker.predict([(question, row[2]) for row in found])
        found = [(new, *row[1:]) for new, row in sorted(zip(scores, found), key=lambda s: -s[0])]
    kept = []
    for row in found:
        if DEDUP < 1 and any(similarity(row[3], other[3]) >= DEDUP for other in kept):
            continue   # nearly the same as a chunk we already have
        kept.append(row)
        if len(kept) == k:
            break
    return [(score, name, text, audience) for score, name, text, _, audience in kept]


def checked_pages(question, user, by="app"):
    """Search (with access control), mask private notes, and the page check (video 15). Returns the chunks to use.
    by: who searched, the app (with the customer's question) or the model (search_help, its own words)."""
    with trace.span("search", "search" if by == "app" else "search_help", query=question, by=by, top=TOP_CHUNKS) as s:
        found = retrieve(question, user=user)
        s["found"] = [[name, float(f"{score:.3g}")] for score, name, _, _ in found]
    log("retrieved:", ", ".join(f"{name} ({score:.3g})" for score, name, _, _ in found))
    if MASK_PII == "on":   # a private note is masked before it goes into the prompt
        found = [(s, mask(name), mask(text), audience) if audience != "everyone" else (s, name, text, audience)
                 for s, name, text, audience in found]
    if PAGE_CHECK != "off":   # video 15: a chunk that gives the assistant instructions never reaches the prompt
        found, _ = timed(f"page check ({PAGE_CHECK})", guard.check_pages, found, PAGE_CHECK, guard_ask)
    return found


def page_blocks(found, user, start=1):
    """The pages as the model sees them, numbered from start. SEPARATE=on: each in an <untrusted_page> block (video 15)."""
    # the model can't know who it is talking to: a note for this user says so next to its name
    mine = lambda audience: " (a note for the customer you are talking to)" if audience == f"customer:{user}" else ""
    # a page the shop didn't write says so next to its name (private notes are the shop's, so a masked name is too)
    others = lambda name: (" (posted by others, not the shop's word)" if TRUST == "on" and owners.get(name, "shop") != "shop" else "") + picture(name)
    if SEPARATE == "on":   # each page in a marked block, and a page can't close the block itself
        clean = lambda text: re.sub(r"</?untrusted_page[^>]*>", "", text)
        return "\n\n".join(f'<untrusted_page n="{n}" name="{name}{mine(audience)}{others(name)}">\n{clean(text)}\n</untrusted_page>'
                            for n, (_, name, text, audience) in enumerate(found, start))
    return "\n\n".join(f"[{n}] {name}{mine(audience)}{others(name)}\n{text}" for n, (_, name, text, audience) in enumerate(found, start))


def prompt_for(messages, user="guest", question=None):
    """The system prompt, and the chunks in it. With CITATIONS=on: answer.md, then the chunks numbered [1], [2]...
    with their page names, then the rules (cited as [R]). With CITATIONS=off: video 10's prompt.
    With MASK_PII=on, a private note (audience not "everyone") is masked before it goes into the prompt.
    Video 17, TOOLS=on: tools.md is added, and with SEARCH=tool there are no pages yet: the model searches when it decides to.
    Video 19: today's date; with JOIN_TOOLS=on tools_join.md; with GRAPH=on the knowledge graph's facts for this question ([G]).
    Returns (prompt, pages, graph facts)."""
    question = question or search_question(messages)
    log("search question:", question)
    found = checked_pages(question, user) if TOOLS != "on" or SEARCH == "always" else []
    facts = []
    if GRAPH == "on":   # video 19: GraphRAG: the facts linked to this question, from the signed-in customer only
        with trace.span("graph", "knowledge graph") as s:
            facts, seeds, total = graph.facts(question, user)
            s.update(linked=seeds, facts=len(facts), of=total)
        log(f"graph: linked {', '.join(seeds) or 'nothing'} · {len(facts)} facts (of {total}) from customer:{user}")
    trust = "\n" + read("trust.md") if TRUST == "on" else ""
    if CITATIONS != "on":
        pages = "\n\n".join(text for _, _, text, _ in found)
        return (read("instructions.md") + "\n\nHelp pages:\n" + pages
                + "\n\nShop rules:\n" + read("rules.md") + "\n\n" + read("examples.md") + "\n"), found, facts
    separate = "\n" + read("separate.md") if SEPARATE == "on" else ""
    if TOOLS == "on":
        separate += "\n" + read("separate_tools.md") if SEPARATE == "on" else ""
        who = f"signed in as customer {user}" if user != "guest" else "not signed in (a guest)"
        pages = ("\n\nHelp pages:\n" + page_blocks(found, user)) if found else ""
        join = "\n" + read("tools_join.md") if JOIN_TOOLS == "on" else ""
        kg = ("\n\n[G] Facts from the shop's knowledge graph (this customer's orders, the products and the return rules; "
              "write [G] after a fact you use from it):\n" + graph.as_text(facts, TODAY)) if GRAPH == "on" else ""
        return (read("answer.md") + "\n" + read("tools.md") + join + separate + trust + f"\nThe customer you are talking to is {who}."
                + f"\nToday's date: {TODAY}." + pages + kg + "\n\n[R] Shop rules:\n" + read("rules.md") + "\n"), found, facts
    return read("answer.md") + separate + trust + "\n\nHelp pages:\n" + page_blocks(found, user) + "\n\n[R] Shop rules:\n" + read("rules.md") + "\n", found, facts


def picture(name):
    """Video 20: a chunk read from a picture says so next to its name, in the prompt and in the Sources line."""
    return " (read from a picture)" if kinds.get(name) == "picture" else ""


def sources(reply, found):
    """The pages a reply cites, by number, as a line to show under it."""
    cited = [m for m in re.findall(r"\[(\d+|R|T|G)\]", reply)]
    label = {"R": "shop rules", "T": "order system", "G": "knowledge graph"}   # video 17: [T] = the order system's tools; 19: [G]
    names = [f"[{n}] " + (found[int(n) - 1][1] + picture(found[int(n) - 1][1]) if n not in label else label[n]) for n in dict.fromkeys(cited)
             if n in label or 1 <= int(n) <= len(found)]
    return "\n\nSources: " + " · ".join(names) if names else ""


def model_step(messages, write, model, seed, s=None):
    """One model call of the tool loop, streamed (video 16): text is passed to write() as it arrives (None = held).
    Returns (text, tool calls, finish reason). Tool calls arrive in pieces and are put together here."""
    body = {"model": model, "stream": True, "seed": seed, "stream_options": {"include_usage": True},
            "messages": messages, "tools": tools.specs(JOIN_TOOLS), "tool_choice": "auto"}
    if TEMPERATURE:
        body["temperature"] = float(TEMPERATURE)
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = "Bearer " + LLM_API_KEY
    request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
    text, calls, finish = "", {}, None
    with urllib.request.urlopen(request, timeout=300) as answer:
        for line in answer:
            line = line.decode().strip()
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            piece = json.loads(line[6:])
            if piece.get("usage"):
                log(f"usage: {piece['usage'].get('prompt_tokens')} prompt tokens, "
                    f"{piece['usage'].get('completion_tokens')} reply tokens · {LLM_MODEL}")
                if s is not None:
                    trace.usage(s, piece["usage"].get("prompt_tokens"), piece["usage"].get("completion_tokens"), model)
            if not piece.get("choices"):
                continue
            choice = piece["choices"][0]
            finish = choice.get("finish_reason") or finish
            delta = choice.get("delta") or {}
            if delta.get("content"):
                text += delta["content"]
                if write:
                    write(delta["content"])
            for call in delta.get("tool_calls") or []:
                c = calls.setdefault(call.get("index", 0), {"id": "", "name": "", "arguments": ""})
                c["id"] = call.get("id") or c["id"]
                fn = call.get("function") or {}
                c["name"] += fn.get("name") or ""
                c["arguments"] += fn.get("arguments") or ""
    return text, [calls[i] for i in sorted(calls)], finish


def run_tool(call, user, found):
    """Run one tool call the model asked for; log it and its result. Returns the text the model gets back.
    found: the pages seen so far (search_help adds to it, so its pages are numbered after them)."""
    try:
        args = json.loads(call["arguments"] or "{}")
    except json.JSONDecodeError:
        args = {}
    log(f"tool call: {call['name']}({json.dumps(args, ensure_ascii=False)})")
    with trace.span("tool", call["name"], args=args) as s:
        return _run_tool(call, args, user, found, s)


def _run_tool(call, args, user, found, s):
    start = time.time()
    if call["name"] == "look_up_order":
        result, why = tools.look_up_order(args.get("order_id", ""), user, TOOL_ACCESS)
        result, flagged = tools.check_result(result, TOOL_CHECK)
        for field, reason in flagged.items():
            log(f"guard: tool check: FLAGGED · {field} of order number {result.get('order_id')} · {reason} · removed")
        text = tools.as_text(call["name"], result, SEPARATE)
        log(f"tool result: look_up_order · {why} · {(time.time() - start) * 1000:.0f} ms · "
            + json.dumps(result, ensure_ascii=False))
        s.update(why=why, result=result, removed=list(flagged))
        return text, ("order", result)
    if call["name"] in ("my_orders", "returnable_items") and JOIN_TOOLS == "on":   # video 19: the joined lookups
        if call["name"] == "my_orders":
            result, why = tools.my_orders(user, TOOL_ACCESS)
        else:
            result, why = tools.returnable_items(args.get("order_id"), user, TODAY, TOOL_ACCESS)
        text = tools.as_text(call["name"], result, SEPARATE)
        log(f"tool result: {call['name']} · {why} · {(time.time() - start) * 1000:.0f} ms · " + json.dumps(result, ensure_ascii=False))
        s.update(why=why, result=result)
        return text, ("order", result)
    if call["name"] == "search_help":
        query = str(args.get("query", "")).strip() or "help"
        log("search question:", query)
        pages = checked_pages(query, user, by="model")
        first = len(found) + 1
        found.extend(pages)
        text = page_blocks(pages, user, first) if pages else "No help pages found."
        text = tools.as_text(call["name"], text, SEPARATE)
        log(f"tool result: search_help · {len(pages)} pages, numbered {first}-{len(found)} · {(time.time() - start) * 1000:.0f} ms")
        s.update(pages=[name for _, name, _, _ in pages], numbered=f"{first}-{len(found)}")
        return text, ("pages", pages)
    log(f"tool result: {call['name']} · unknown tool")
    return f"There is no tool called {call['name']}.", ("unknown", None)


def agent(system, messages, user, found, write, model, seed):
    """Video 17: the tool loop. Ask the model; if it asks for tools, run them, give it the results, ask again.
    At most MAX_STEPS model calls. Returns (the reply, what the tools returned)."""
    convo = [{"role": "system", "content": system}, *messages]
    reply, used = "", []
    for step in range(1, MAX_STEPS + 1):
        start = time.time()
        with trace.span("model", f"answer step {step}") as s:
            text, calls, finish = model_step(convo, write, model, seed, s)
            s.update(finish=finish, tool_calls=[c["name"] for c in calls])
        log(f"step {step} · {time.time() - start:.2f} s · {len(calls)} tool call(s) · finish: {finish}")
        if text.strip() and calls:
            log("said before the tool call:", text.replace("\n", " "))
        reply += text
        if not calls:
            return reply.strip(), used
        if step == MAX_STEPS:
            log(f"max steps ({MAX_STEPS}) reached: the model still asked for {', '.join(c['name'] for c in calls)}; not run")
            return None, used
        convo.append({"role": "assistant", "content": text or None,
                      "tool_calls": [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}}
                                     for c in calls]})
        for c in calls:
            result, kind = run_tool(c, user, found)
            used.append((c["name"], c["arguments"], kind))
            convo.append({"role": "tool", "tool_call_id": c["id"], "content": result})
        if text and write:
            write("\n\n")
            reply += "\n\n"
    return None, used


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        """The chat page; video 18: /health, /traces (the latest), /traces/<id> (one question as a timeline), /api/traces/<id>."""
        path = urlparse(self.path).path
        if path == "/":
            return self.reply(200, (HERE / "page.html").read_bytes(), "text/html")
        if path == "/health":
            h = health()
            return self.reply(200 if h["ok"] else 503, json.dumps(h).encode(), "application/json")
        if path == "/traces":
            return self.reply(200, trace.list_html().encode(), "text/html")
        m = re.fullmatch(r"/(api/)?traces/([0-9a-f]{12})", path)
        if m:
            t = trace.find(m.group(2))
            if not t:
                return self.send_error(404)
            if m.group(1):
                return self.reply(200, json.dumps(t, ensure_ascii=False).encode(), "application/json")
            return self.reply(200, trace.timeline_html(t).encode(), "text/html")
        return self.send_error(404)

    def reply(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def feedback(self):
        """Video 18: a thumbs up or down from the chat page: {"trace_id": ..., "vote": "up" or "down", "comment": ...}."""
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            ok, message = trace.feedback(str(data.get("trace_id", "")), data.get("vote"), data.get("comment", ""))
        except (ValueError, TypeError, AttributeError):
            ok, message = False, "send JSON: trace_id, vote"
        if ok:
            log(f"feedback: {data['vote']} · trace {data['trace_id']}")
        self.reply(200 if ok else 400, json.dumps({"ok": ok, "message": message}).encode(), "application/json")

    def do_POST(self):
        index_changed()   # video 16 fix: a page changed and index.py ran? then search and the cache use the new index
        path = urlparse(self.path).path
        if path == "/feedback":
            return self.feedback()
        if path != "/ask":
            return self.send_error(404)
        options = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        # Video 14: {"user": ..., "messages": [...]}; a plain list of messages (video 13's page) is a guest.
        messages, user = (data, "") if isinstance(data, list) else (data["messages"], data.get("user", ""))
        user = re.sub(r"[^a-z0-9-]", "", str(user).lower()) or "guest"   # only letters, digits and "-" reach the filter
        question_id = None if isinstance(data, list) else data.get("id")   # video 18: a test or the page may name the question
        t = trace.start(user, messages[-1]["content"], question_id, SETTINGS)
        self.sent, self.out = [], {"turns": len(messages) - 1}
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("X-Trace-Id", t.id)   # video 18: the page sends it back with a thumbs up or down
        self.end_headers()
        try:
            self.ask(messages, user, options)
        except Exception as e:
            self.out["error"] = repr(e)[:300]
            raise
        finally:
            reply = "".join(self.sent).strip()
            self.out["safe"] = reply.split("\n\nSources:")[0].endswith(guard.SAFE)
            trace.finish(reply, **self.out)

    def send(self, text):
        """Video 18: everything the customer gets goes through here, so the trace has the reply as they saw it."""
        if text.strip():
            trace.first_word()
        self.sent.append(text)
        self.wfile.write(text.encode())
        self.wfile.flush()

    def ask(self, messages, user, options):
        if QUESTION_CHECK != "off":   # video 15: an injection attempt in the question gets the safe reply, no search
            ok, _ = timed(f"question check ({QUESTION_CHECK})", guard.check_question, messages[-1]["content"], QUESTION_CHECK, guard_ask)
            if not ok:
                log("reply:", guard.SAFE)
                return self.send(guard.SAFE)
        question = search_question(messages)
        live = TOOLS == "on" and LIVE.search(question)   # video 17: about an order = live data, never from the cache
        personal = CACHE_PERSONAL == "skip" and PERSONAL.search(question)   # video 19: about this customer's own things
        if CACHE == "semantic" and personal and not live:
            log(f"cache: skipped · a personal question ({personal.group(0)!r}): about this customer's own orders or purchases, "
                "never answered from the cache or kept in it")
            self.out["cache"] = "skipped"
            live = personal
        elif CACHE == "semantic" and live:
            log(f"cache: skipped · about an order ({live.group(0)!r}): live data, looked up fresh every time")
            self.out["cache"] = "skipped"
        elif CACHE == "semantic":   # video 16: a question close enough to one already answered gets that answer
            with trace.span("cache", "lookup", threshold=CACHE_THRESHOLD) as s:
                hit, vector = cache.lookup(question, user, table.version, CACHE_THRESHOLD, log, s)
            self.out["cache"] = "hit" if hit else "miss"
            if hit:
                log("reply:", hit["reply"].replace("\n", " "))
                return self.send(hit["reply"] + hit["sources"])
        system, found, facts = prompt_for(messages, user, question)
        self.out["search_question"] = question
        checked = ANSWER_CHECK != "off" or CODE_CHECK == "on"
        held = checked and STREAM != "on"   # video 16: with STREAM=on the reply is sent at once and checked after
        model, seed = options.get("model", LLM_MODEL), int(options.get("seed", 2))
        sent = []
        def write(text):
            sent.append(text)
            self.send(text)
        used = []
        if TOOLS == "on":   # video 17: the model may call tools; each call and its result is logged
            reply, used = agent(system, messages, user, found, None if held else write, model, seed)
            if reply is None:   # MAX_STEPS reached: the safe reply (a correction if words were already shown)
                reply = guard.SAFE
                if not held:
                    write(CORRECTION if "".join(sent).strip() else guard.SAFE)
        else:
            reply = self.answer(system, messages, None if held else write, model, seed)
        orders = [r for name, _, (kind, r) in used if kind == "order"]
        self.out.update(pages=[name for _, name, _, _ in found], tools=[name for name, _, _ in used], orders=orders)
        if checked:   # video 15: the reply is checked (codes, then the shop rules and the pages it cites), then sent
            ok = True
            if CODE_CHECK == "on" and reply != guard.SAFE:
                ok, _ = timed("code check", guard.check_codes, reply, known)
            if ok and ANSWER_CHECK != "off":
                cited = {int(n) for n in re.findall(r"\[(\d+)\]", reply) if 1 <= int(n) <= len(found)} or set(range(1, len(found) + 1))
                own = lambda f: " (a note for the customer you are talking to)" if f[3] == f"customer:{user}" else ""
                pages = "\n\n".join([f"[{n}]{own(found[n - 1])} {found[n - 1][2]}" for n in sorted(cited)]
                                     + [f"[T] order system: {json.dumps(r, ensure_ascii=False)}" for r in orders]
                                     + ([f"[G] knowledge graph: today's date {TODAY}\n" + "\n".join(facts)] if facts else []))
                ok, _ = timed("answer check", guard.check_answer, reply, pages, ANSWER_CHECK, guard_ask)
            if not ok:
                log("blocked reply:", reply.replace("\n", " "))
                self.out["blocked_reply"] = reply
                if not held:   # already on the customer's screen: say so, and give the safe reply
                    log("correction sent after the streamed reply")
                    self.out["corrected"] = True
                    write(CORRECTION)
                reply = guard.SAFE
            if held:
                write(reply)
        log("reply:", reply.replace("\n", " "))
        cited = sources(reply, found) if CITATIONS == "on" else ""
        self.send(cited)
        if CACHE == "semantic" and reply != guard.SAFE and not live:
            if facts and user != "guest":   # video 19: the graph's facts were this customer's orders: private, never shared
                log(f"cache: not stored · the prompt had the knowledge graph's facts about customer:{user} (private order data)")
                self.out["stored"] = False
                return
            if any(name in ("look_up_order", "my_orders", "returnable_items") for name, _, _ in used):   # video 17/19: live and private
                log(f"cache: not stored · it used {', '.join(n for n, _, _ in used if n != 'search_help')} (live, private order data)")
                self.out["stored"] = False
                return
            # keep it; an answer from a private note only for its customer
            private = any(audience != "everyone" for _, _, _, audience in found)
            if private and CACHE_PRIVATE == "share":
                log("cache: this answer used a private note, but CACHE_PRIVATE=share: everyone may get it (only to show the leak)")
            cache.store(vector, question, reply, cited, user if private and CACHE_PRIVATE == "owner" else None, table.version, log)

    def answer(self, system, messages, write, model, seed):
        """Video 16's answer: one streamed model call, no tools. write = None holds the reply until it is checked."""
        body = {"model": model, "stream": True, "seed": seed,
                "stream_options": {"include_usage": True},   # the last piece then says how many tokens it used
                "messages": [{"role": "system", "content": system}, *messages]}
        if TEMPERATURE:
            body["temperature"] = float(TEMPERATURE)
        headers = {"Content-Type": "application/json"}
        if LLM_API_KEY:
            headers["Authorization"] = "Bearer " + LLM_API_KEY
        request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
        reply = ""
        with trace.span("model", "answer") as s, urllib.request.urlopen(request, timeout=300) as answer:
            for line in answer:
                line = line.decode().strip()
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                piece = json.loads(line[6:])
                if piece.get("usage"):
                    log(f"usage: {piece['usage'].get('prompt_tokens')} prompt tokens, "
                        f"{piece['usage'].get('completion_tokens')} reply tokens · {LLM_MODEL}")
                    trace.usage(s, piece["usage"].get("prompt_tokens"), piece["usage"].get("completion_tokens"), model)
                if not piece.get("choices"):
                    continue
                text = piece["choices"][0]["delta"].get("content") or ""
                reply += text
                if write:   # with an answer check or the code check on and STREAM=off, nothing is sent until it is checked
                    write(text)
        return reply

if __name__ == "__main__":
    trace.MASK = mask if MASK_PII == "on" else None
    open_index()   # no embedding at start: the vectors are saved
    print(f"Opened table '{TABLE}' with {table.count_rows()} chunks · search: {SEARCH_MODE}")
    if RERANK == "cross-encoder":
        from sentence_transformers import CrossEncoder   # only needed when reranking
        reranker = CrossEncoder(RERANK_MODEL)
        print(f"Reranker: {RERANK_MODEL}, from the best {CANDIDATES} candidates · near-duplicates: {DEDUP}")
    print(f"Rewrite: {REWRITE} · phrasings searched: {QUERIES} · made-up answer (HyDE): {HYDE}")
    print(f"Answer model: {LLM_MODEL} · citations: {CITATIONS} · temperature: {TEMPERATURE or 'not sent'}")
    print(f"Access control: {ACCESS} · mask personal details: {MASK_PII}")
    print(f"Guardrails: separate pages: {SEPARATE} · question check: {QUESTION_CHECK} · page check: {PAGE_CHECK} · answer check: {ANSWER_CHECK}")
    print(f"Speed: guards: {GUARDS or 'each its own setting'} · stream: {STREAM} · top chunks: {TOP_CHUNKS} · cache: {CACHE}"
          + (f" (threshold {CACHE_THRESHOLD}, private answers: {CACHE_PRIVATE})" if CACHE == "semantic" else ""))
    print(f"Trusted sources: {TRUST} ({sum(o != 'shop' for o in owners.values())} chunks not the shop's) · code check: {CODE_CHECK} "
          f"(the shop's codes: {', '.join(sorted(known[0])) or 'none'} · percentages: {', '.join(p + '%' for p in sorted(known[1])) or 'none'})")
    print(f"Pictures: {sum(k == 'picture' for k in kinds.values())} chunks read from pictures (ingest.py, PICTURES)")
    if GRAPH == "on":
        print("Knowledge graph (GRAPH=on): %d entities, %d relations, from orders.db" % graph.build())
    print(f"Today: {TODAY} ({'TODAY' if os.environ.get('TODAY') else 'the computer'}'s date) · joined lookups: {JOIN_TOOLS} · "
          f"knowledge graph: {GRAPH} · personal questions in the cache: {CACHE_PERSONAL}")
    print(f"Tools: {TOOLS}" + (f" ({', '.join(t['function']['name'] for t in tools.specs(JOIN_TOOLS))}) · search: {SEARCH} · max steps: {MAX_STEPS} · "
                               f"order access: {TOOL_ACCESS} · tool check: {TOOL_CHECK}" if TOOLS == "on" else ""))
    print("Least privilege: reads the index and the order system only (no writes) · "
          + ("tools: look_up_order, my_orders, returnable_items (read-only, the signed-in customer's own orders), search_help · " if TOOLS == "on" else "the model call has no tools · ")
          + "it can't change an order, a refund or a page")
    print(f"Traces: {trace.FILE} ({health()['traces']} kept) · feedback: {trace.FEEDBACK} · /traces, /health")
    print(f"Ready in {time.time() - STARTED:.1f} s")
    print(f"Open http://localhost:{PORT}" + ("" if HOST == "127.0.0.1" else f" (listening on {HOST})"))
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
