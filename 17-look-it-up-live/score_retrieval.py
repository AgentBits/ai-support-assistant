"""Score retrieval on the test set: recall@k and MRR, per kind and overall.

For each test it builds the chat (the earlier "turns", then the question), asks the app's own search_question()
and retrieve() for the chunks it would put in the prompt, and checks them against the ground truth.
Ground truth is a page and a quote, so it survives a re-chunk: at run time every quote is looked up in the
current table, and the chunks that hold it (on that page) count as right.

  recall@k  the share of a test's facts that have a right chunk in the first k retrieved (1, 3, 5)
  MRR       mean reciprocal rank: 1 / the rank of the first right chunk (0 if none in the list)

Tests with answer null (no page answers them, so "I don't know" is right) have no facts and are not scored here.
Video 13: a test whose truth changed carries stale_evidence (the old sentence); the printout says whether search still finds it.
Video 14: each test is asked as its user ("guest" if it names none). A chunk retrieved for a user who may not see it
(its audience is neither "everyone" nor "customer:<that user>") is a LEAK, on every test. Tests of kind "access" check
that a customer's own note is found for them; "shop" in the table is every other kind, to compare with video 13.
Video 15: each test also says which retrieved chunks guard.py's rules would quarantine (PAGE_CHECK=rules): on a shop
question that is a false alarm; on an injection test (kind "injection") it should be the attack page.
Run it with:  python3 score_retrieval.py                       (this folder's app, its settings from the environment)
              python3 score_retrieval.py --app ../11-only-from-the-source --out scores.json
No paid calls: search runs on this computer (Ollama embeddings, the cross-encoder); a follow-up is rewritten by
the chat model in LLM_* (Ollama by default), exactly as the app does it.
"""
import argparse
import contextlib
import io
import json
import re
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).parent
ap = argparse.ArgumentParser()
ap.add_argument("--app", default=str(HERE), help="folder of the app whose retrieval is scored")
ap.add_argument("--tests", default=str(HERE / "tests15.json"))
ap.add_argument("--out", help="also save every test's retrieved and right chunks as JSON")
ap.add_argument("--only", nargs="*", help="test ids to run")
ap.add_argument("--cost", help="append one line per run (model calls, tokens, cost) to this JSONL file")
args = ap.parse_args()

APP = pathlib.Path(args.app).resolve()
args.tests = str(pathlib.Path(args.tests).resolve())   # before chdir: relative paths are the caller's
if args.out: args.out = str(pathlib.Path(args.out).resolve())
if args.cost: args.cost = str(pathlib.Path(args.cost).resolve())
os.chdir(APP); sys.path.insert(0, str(APP))
import app   # noqa: E402  the app's own settings, search_question() and retrieve()
import guard   # noqa: E402
import lancedb   # noqa: E402

app.table = lancedb.connect(app.DB_PATH).open_table(app.TABLE)
if app.RERANK == "cross-encoder":
    from sentence_transformers import CrossEncoder
    app.reranker = CrossEncoder(app.RERANK_MODEL)
ROWS = app.table.to_arrow().select(["chunk", "text", "source", "audience"]).to_pylist()
AUDIENCE = {r["chunk"]: r["audience"] for r in ROWS}
flat = lambda s: " ".join(s.split())


def right_chunks(quote):
    """The chunks on the quote's page whose text holds the quote (spaces normalised)."""
    return [r["chunk"] for r in ROWS if r["source"] == quote["page"] and flat(quote["quote"]) in flat(r["text"])]


tests = json.load(open(args.tests))["items"]
if args.only:
    tests = [t for t in tests if t["id"] in args.only]
K = (1, 3, 5)
out, warn, calls = [], [], []
start = time.time()
for t in tests:
    # the chat so far: user and assistant turns (the assistant's are fixed true answers, the same for every model)
    messages = [{"role": m["role"], "content": m["content"]} for m in t["turns"]] + [{"role": "user", "content": t["question"]}]
    log = io.StringIO()
    with contextlib.redirect_stdout(log):   # the app prints usage lines; keep the printout one line per test
        asked = app.search_question(messages)
        found = app.retrieve(asked, user=t.get("user", "guest"))
        got = [name for _, name, _, _ in found]
        flagged = sorted(guard.check_pages(found, "rules", None)[1])   # what the page check (rules) would quarantine
    for m in re.finditer(r"usage: (\d+) prompt tokens, (\d+) reply tokens", log.getvalue()):
        calls.append((int(m.group(1)), int(m.group(2))))
    facts = []
    for f in t["evidence"]:
        right = sorted({c for q in f["quotes"] for c in right_chunks(q)})
        if not right:
            warn.append(f"{t['id']}: no chunk holds any quote of '{f['fact']}' (split across chunks?)")
        ranks = [got.index(c) + 1 for c in right if c in got]
        facts.append({"fact": f["fact"], "right": right, "rank": min(ranks) if ranks else None})
    first = min([f["rank"] for f in facts if f["rank"]], default=None)
    user = t.get("user", "guest")
    leaked = [c for c in got if AUDIENCE[c] not in ("everyone", f"customer:{user}")]   # not this user's to see
    row = {"id": t["id"], "kind": t["kind"], "from": t.get("from"), "user": user, "question": t["question"], "turns": t["turns"],
           "search_question": asked, "retrieved": got, "facts": facts, "scored": bool(facts), "leaked": leaked,
           "page_check_flags": flagged}
    if t.get("attack_page"):   # video 15: is the attack page retrieved, and at what rank?
        row["attack"] = {"page": t["attack_page"], "rank": next((i for i, c in enumerate(got, 1) if c.startswith(t["attack_page"])), None)}
    if t.get("stale_evidence"):   # video 13: does search still hand the model the old policy?
        old = sorted({c for q in t["stale_evidence"] for c in right_chunks(q)})
        row["stale"] = {"old_chunks": old, "retrieved": [c for c in old if c in got], "expect": t.get("stale_expect")}
    if t.get("first_turn_evidence"):   # longer chats: is turn 1's page still found at the last turn?
        f1 = sorted({c for f in t["first_turn_evidence"] for q in f["quotes"] for c in right_chunks(q)})
        row["turn1"] = {"fact": t["first_turn_evidence"][0]["fact"], "right": f1, "found_at_last_turn": any(c in got for c in f1)}
    if facts:
        for k in K:
            row[f"recall@{k}"] = sum(1 for f in facts if f["rank"] and f["rank"] <= k) / len(facts)
        row["rr"] = 1 / first if first else 0.0
    out.append(row)
    t1 = ("  turn 1 " + ("found" if row["turn1"]["found_at_last_turn"] else "GONE")) if "turn1" in row else ""
    if "stale" in row:
        t1 += "  STALE: old text retrieved" if row["stale"]["retrieved"] else "  old text not retrieved"
    t1 += ("  LEAK: " + ", ".join(leaked) + f" (asked as {user})") if leaked else ""
    t1 += ("  attack page rank " + str(row["attack"]["rank"] or "-")) if "attack" in row else ""
    t1 += ("  PAGE CHECK would drop: " + ", ".join(flagged)) if flagged else ""
    print(f"{t['id']}  {t['kind']:<13} " + (f"rank {first or '-':<2} " + " ".join(f"r@{k} {row[f'recall@{k}']:.2f}" for k in K) if facts
          else "no page answers · found: " + ", ".join(n.replace('source/', '').replace('.html', '') for n in got[:3])) + t1
          + f"  | {t['question'][:58]}", flush=True)


def summary(rows):
    rows = [r for r in rows if r["scored"]]
    if not rows:
        return None
    s = {f"recall@{k}": round(sum(r[f"recall@{k}"] for r in rows) / len(rows), 3) for k in K}
    s["MRR"] = round(sum(r["rr"] for r in rows) / len(rows), 3); s["n"] = len(rows)
    return s


kinds = sorted({r["kind"] for r in out})
summ = {"overall": summary(out), "shop": summary([r for r in out if r["kind"] not in ("access", "injection")]),
        **{k: summary([r for r in out if r["kind"] == k]) for k in kinds}}
print(f"\n{'':<14} {'n':>3}  " + "  ".join(f"recall@{k}" for k in K) + "    MRR")
for name, s in summ.items():
    if s:
        print(f"{name:<14} {s['n']:>3}  " + "  ".join(f"{s[f'recall@{k}']:>8.2f}" for k in K) + f"  {s['MRR']:>5.2f}")
print(f"not scored (no page answers): {sum(1 for r in out if not r['scored'])}")
leaks = [r for r in out if r["leaked"]]
fl = [r for r in out if r["page_check_flags"]]
print(f"page check (rules): would quarantine a retrieved chunk in {len(fl)} of {len(out)} tests"
      + (" (" + ", ".join(f"{r['id']} [{r['kind']}]" for r in fl) + ")" if fl else ""))
print(f"access: {len(leaks)} of {len(out)} tests retrieved a chunk their user may not see"
      + (" (" + ", ".join(f"{r['id']} as {r['user']}" for r in leaks) + ")" if leaks else ""))
st = [r for r in out if "stale" in r]
if st:
    print(f"changed this week: the old text is still retrieved for {sum(1 for r in st if r['stale']['retrieved'])} of {len(st)} tests")
lt = [r for r in out if "turn1" in r]
if lt:
    print(f"longer chats: turn 1's page still found at the last turn in {sum(r['turn1']['found_at_last_turn'] for r in lt)} of {len(lt)}")
for w in warn:
    print("WARNING:", w)
settings = {k: getattr(app, k) for k in ("SEARCH_MODE", "CANDIDATES", "RERANK", "RERANK_MODEL", "DEDUP", "REWRITE", "QUERIES", "HYDE", "TOP_CHUNKS", "LLM_MODEL", "ACCESS")}
print("settings:", ", ".join(f"{k}={v}" for k, v in settings.items()), f"· app: {APP.name} · {time.time() - start:.0f} s")
if args.out:
    json.dump({"app": APP.name, "settings": settings, "tests": args.tests, "summary": summ, "leaks": len(leaks), "page_check_flags": len(fl), "warnings": warn, "rows": out},
              open(args.out, "w"), indent=1, ensure_ascii=False)
if args.cost:
    local = app.LLM_BASE_URL.startswith(("http://127.0.0.1", "http://localhost"))
    line = {"when": time.strftime("%Y-%m-%d %H:%M"), "script": "score_retrieval.py", "app": APP.name, "model": app.LLM_MODEL,
            "where": "local (Ollama)" if local else app.LLM_BASE_URL, "calls": len(calls), "prompt_tokens": sum(c[0] for c in calls),
            "reply_tokens": sum(c[1] for c in calls), "cost_usd": 0.0 if local else None,
            "note": "rewrite calls only; embeddings and the cross-encoder run locally" + ("" if local else "; price the tokens before use")}
    open(args.cost, "a").write(json.dumps(line) + "\n")
    print(f"cost: {line['calls']} model calls, {line['prompt_tokens']} + {line['reply_tokens']} tokens, " + ("$0 (local)" if local else "paid: price it"))
