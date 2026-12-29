"""Look inside re-ranking: how search scores a chunk, how the cross-encoder scores it, the funnel, the time it costs,
and the near-duplicate filter.

It uses app.py's own search(), retrieve() and settings, and the same cross-encoder, so every number is what the app sees.
Run it with:  python demo_rerank.py                                  (the video's question)
              python demo_rerank.py "Do you offer free delivery?"
              add  --out out.json  to save everything
"""
import contextlib
import io
import json
import statistics
import sys
import time
import urllib.request

import lancedb
from sentence_transformers import CrossEncoder

import app

args = sys.argv[1:]
out_path = None
if "--out" in args:
    out_path = args.pop(args.index("--out") + 1)
    args.remove("--out")
QUESTION = args[0] if args else "Hi, I bought shoes from you. How long do I have to return them?"
DEDUP_LINE = 0.9   # the near-duplicate setting tried in the video


def short(name):
    return name.replace("source/site/", "").replace("source/pdf/", "")


def quiet(f, *a):
    """Call f without its printed lines (the app prints what it retrieved)."""
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def prompt_tokens(question):
    """How many tokens the app's prompt for this question is, counted by the chat model itself (Ollama)."""
    body = {"model": app.LLM_MODEL, "stream": False, "options": {"num_predict": 1},
            "messages": [{"role": "system", "content": quiet(app.prompt_for, question)}, {"role": "user", "content": question}]}
    base = app.LLM_BASE_URL.removesuffix("/v1")
    with urllib.request.urlopen(urllib.request.Request(base + "/api/chat", json.dumps(body).encode()), timeout=300) as r:
        return json.load(r)["prompt_eval_count"]


if __name__ == "__main__":
    app.table = lancedb.connect(app.DB_PATH).open_table(app.TABLE)
    t = time.time()
    app.reranker = CrossEncoder(app.RERANK_MODEL)
    load_s = time.time() - t
    app.reranker.predict([("warm up", "warm up")])

    # 1. Search: 10 candidates, scored without ever reading question and chunk together.
    found = app.search(QUESTION, app.CANDIDATES)
    q_vec = app.embed([QUESTION])[0]
    cands = [{"rank": i + 1, "chunk": name, "rrf": score, "meaning": app.similarity(q_vec, vec), "text": text}
             for i, (score, name, text, vec) in enumerate(found)]

    # 2. The cross-encoder reads question and chunk as one input, and gives one score.
    tok = app.reranker.tokenizer
    pair = tok(QUESTION, cands[0]["text"])
    pair_tokens = tok.convert_ids_to_tokens(pair["input_ids"])
    scores = app.reranker.predict([(QUESTION, c["text"]) for c in cands])
    for c, s in zip(cands, scores):
        c["rerank"] = float(s)
    order = sorted(cands, key=lambda c: -c["rerank"])
    for i, c in enumerate(order):
        c["new_rank"] = i + 1

    # 3. Time: the same 10 pairs five times, and all chunks once (every one of them, for the "why not all" question).
    ms10 = []
    for _ in range(5):
        t = time.time(); app.reranker.predict([(QUESTION, c["text"]) for c in cands]); ms10.append((time.time() - t) * 1000)
    rows = app.table.to_arrow().select(["chunk", "text"]).to_pylist()
    t = time.time(); app.reranker.predict([(QUESTION, r["text"]) for r in rows]); ms_all = (time.time() - t) * 1000

    # 4. Near duplicates: how similar each candidate is to every other one, and what the filter drops.
    vec_of = {name: vec for _, name, _, vec in found}
    pairs = sorted(([a["chunk"], b["chunk"], app.similarity(vec_of[a["chunk"]], vec_of[b["chunk"]])]
                    for i, a in enumerate(cands) for b in cands[i + 1:]), key=lambda p: -p[2])
    kept, skipped = [], []
    for c in order:
        near = [k for k in kept if app.similarity(vec_of[c["chunk"]], vec_of[k]) >= DEDUP_LINE]
        if near:
            skipped.append({"chunk": c["chunk"], "like": near[0], "sim": app.similarity(vec_of[c["chunk"]], vec_of[near[0]])})
            continue
        kept.append(c["chunk"])
        if len(kept) == app.TOP_CHUNKS:
            break

    # 5. Check against the app itself, and count the prompt's tokens in three settings.
    settings = {"none": ("none", 1.0), "re-ranker": ("cross-encoder", 1.0), f"re-ranker + filter {DEDUP_LINE}": ("cross-encoder", DEDUP_LINE)}
    app_lists, tokens = {}, {}
    for label, (rerank, dedup) in settings.items():
        app.RERANK, app.DEDUP = rerank, dedup
        app_lists[label] = [name for _, name, _ in app.retrieve(QUESTION)]
        tokens[label] = prompt_tokens(QUESTION)
    app.RERANK, app.DEDUP = "cross-encoder", 1.0

    print(f'"{QUESTION}"')
    print(f"\nsearch ({app.SEARCH_MODE}) finds {len(cands)} candidates; the re-ranker ({app.RERANK_MODEL}) scores each pair:")
    print("  search rank  meaning   re-ranker  new rank  chunk")
    for c in cands:
        print(f"  {c['rank']:>5}        {c['meaning']:.3f}    {c['rerank']:.4f}     {c['new_rank']:>3}      {short(c['chunk'])}")
    print(f"\none pair as the cross-encoder reads it: {len(pair_tokens)} tokens, question and chunk joined:")
    print("  " + " ".join(pair_tokens[:28]) + " …")
    print(f"\ntime on this computer: 10 pairs {statistics.median(ms10):.0f} ms (median of 5); all {len(rows)} chunks {ms_all:.0f} ms; "
          f"model load {load_s:.1f} s")
    print(f"\nnear duplicates among the 10 (cosine of their vectors), the closest pairs:")
    for a, b, s in pairs[:5]:
        print(f"  {s:.3f}  {short(a)}  ~  {short(b)}")
    print(f"filter at {DEDUP_LINE}: skips " + (", ".join(f"{short(s['chunk'])} ({s['sim']:.3f} like {short(s['like'])})" for s in skipped) or "nothing"))
    print("\nthe app's own five chunks and the prompt's size (tokens, counted by the chat model):")
    for label in settings:
        print(f"  {label:22} {tokens[label]:4} tokens · " + ", ".join(short(n) for n in app_lists[label]))
    if out_path:
        json.dump({"question": QUESTION, "model": app.RERANK_MODEL, "candidates": cands, "pair_tokens": pair_tokens,
                   "ms10": ms10, "ms_all": ms_all, "all_chunks": len(rows), "load_s": load_s, "pairs": pairs,
                   "dedup_line": DEDUP_LINE, "skipped": skipped, "kept": kept, "app_lists": app_lists, "tokens": tokens,
                   "machine": __import__("platform").node()}, open(out_path, "w"), indent=1)
