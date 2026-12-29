"""Look inside asking better: what search gets from a follow-up, the rewritten question, other phrasings,
a made-up answer (HyDE), and how each one changes the chunks that are found.

It uses app.py's own functions, prompts and settings, so every number is what the app sees.
Run it with:  python demo_ask.py                                          (the video's chat)
              python demo_ask.py "How much is the BK-2230?" "Is it waterproof?"
              add  --answer "our-shoes.html · part 2"  to see where that chunk lands each way
              add  --out out.json  to save everything
"""
import contextlib
import io
import json
import sys

import lancedb

import app

args = sys.argv[1:]
out_path = answer = None
if "--out" in args:
    out_path = args.pop(args.index("--out") + 1)
    args.remove("--out")
if "--answer" in args:
    answer = args.pop(args.index("--answer") + 1)
    args.remove("--answer")
FIRST, FOLLOW = args if len(args) == 2 else ("Do you sell gift cards?", "Can I return one?")
PHRASINGS = 3   # QUERIES for the multi-query part


def short(name):
    return name.replace("source/site/", "").replace("source/pdf/", "")


def quiet(f, *a):
    """Call f without its printed lines (the app prints what it searched and retrieved)."""
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def ranked(found):
    return [{"rank": i, "chunk": short(name), "score": round(score, 4)} for i, (score, name, *_) in enumerate(found, 1)]


def where(found):
    """The rank of the --answer chunk in a list, or None."""
    names = [short(f[1]) for f in found]
    return names.index(answer) + 1 if answer in names else None


app.table = lancedb.connect(app.DB_PATH).open_table(app.TABLE)
out = {"chat": [FIRST, FOLLOW], "model": app.LLM_MODEL, "search_mode": app.SEARCH_MODE, "candidates": app.CANDIDATES}

print("Customer:", FIRST)

def chat_reply(question):
    """The app's own first reply to the first question (RERANK as set), without streaming."""
    body = {"model": app.LLM_MODEL, "stream": False, "temperature": app.TEMPERATURE, "seed": 2,
            "messages": [{"role": "system", "content": quiet(app.prompt_for, [{"role": "user", "content": question}])},
                         {"role": "user", "content": question}]}
    request = app.urllib.request.Request(app.LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
    with app.urllib.request.urlopen(request, timeout=300) as reply:
        return json.loads(reply.read())["choices"][0]["message"]["content"].strip()


if app.RERANK == "cross-encoder":
    from sentence_transformers import CrossEncoder
    app.reranker = CrossEncoder(app.RERANK_MODEL)
first_reply = chat_reply(FIRST)
print("Assistant:", first_reply)
messages = [{"role": "user", "content": FIRST}, {"role": "assistant", "content": first_reply},
            {"role": "user", "content": FOLLOW}]
out["first_reply"] = first_reply

# 1. What search gets without rewriting: only the last message
print("\n1. Search with the last message only (before the re-ranker):", FOLLOW)
alone = app.search(FOLLOW, app.CANDIDATES)
out["alone"] = ranked(alone)
for r in out["alone"][:5]:
    print(f"   {r['rank']}. {r['score']:.4f}  {r['chunk']}")



# 3. The rewritten question, and what search finds with it
app.REWRITE = "chat"
rewritten = app.search_question(messages)
print("\n2. Rewritten with the chat (rewrite.md):", rewritten)
found = app.search(rewritten, app.CANDIDATES)
out["rewritten"] = rewritten
out["rewritten_found"] = ranked(found)
for r in out["rewritten_found"][:5]:
    print(f"   {r['rank']}. {r['score']:.4f}  {r['chunk']}")

# 4. Multi-query: other phrasings, each searched, then merged by rank (RRF)
app.QUERIES, app.HYDE = PHRASINGS, "off"
texts = app.search_texts(rewritten)
lists = [app.search(t, app.CANDIDATES) for t in texts]
merged = app.merge(lists, app.CANDIDATES)
print(f"\n3. {len(texts)} phrasings (phrasings.md), each searched, merged by rank:")
out["phrasings"] = [{"text": t, "found": ranked(l)} for t, l in zip(texts, lists)]
out["merged"] = ranked(merged)
for t, l in zip(texts, lists):
    print("   -", t, "→", ", ".join(short(f[1]) for f in l[:3]))
print("   merged:", ", ".join(f"{short(f[1])} ({f[0]:.4f})" for f in merged[:5]))

# 5. HyDE: a made-up answer, searched by meaning. How close is each text to the chunks?
app.QUERIES, app.HYDE = 1, "on"
made_up = app.search_texts(rewritten)[-1]
print("\n4. Made-up answer (hyde.md):", made_up)
q_vec, h_vec = app.embed([rewritten, made_up])
rows = app.table.to_arrow().select(["chunk", "vector"]).to_pylist()
close_q = sorted(((app.similarity(q_vec, r["vector"]), short(r["chunk"])) for r in rows), reverse=True)
close_h = sorted(((app.similarity(h_vec, r["vector"]), short(r["chunk"])) for r in rows), reverse=True)
out["made_up"] = made_up
out["meaning_question"] = [{"rank": i, "chunk": c, "cosine": round(s, 4)} for i, (s, c) in enumerate(close_q[:10], 1)]
out["meaning_made_up"] = [{"rank": i, "chunk": c, "cosine": round(s, 4)} for i, (s, c) in enumerate(close_h[:10], 1)]
print("   meaning search, the question:  ", ", ".join(f"{c} ({s:.3f})" for s, c in close_q[:3]))
print("   meaning search, the made-up answer:", ", ".join(f"{c} ({s:.3f})" for s, c in close_h[:3]))

if answer:
    rank_q = [c for _, c in close_q].index(answer) + 1
    rank_h = [c for _, c in close_h].index(answer) + 1
    cos_q = dict((c, s) for s, c in close_q)[answer]
    cos_h = dict((c, s) for s, c in close_h)[answer]
    out["answer"] = {"chunk": answer, "alone": where(alone), "rewritten": where(found), "merged": where(merged),
                     "meaning_question": {"rank": rank_q, "cosine": round(cos_q, 4)},
                     "meaning_made_up": {"rank": rank_h, "cosine": round(cos_h, 4)}}
    print(f"\nThe answer chunk ({answer}): last message alone: {where(alone)} · rewritten: {where(found)} · "
          f"merged phrasings: {where(merged)} · by meaning, question {rank_q} ({cos_q:.3f}), made-up answer {rank_h} ({cos_h:.3f})")

if out_path:
    json.dump(out, open(out_path, "w"), indent=1)
    print("Saved", out_path)
