"""A judge model grades the assistant's replies to the test set: right (with every condition) and faithful (nothing the pages
don't say), with a reason. The instructions are in judge.md; the call is the app's own ask_model(), so the judge is whatever
model LLM_* names (Claude Haiku 5.5 in this series). Check a judge against a person's grades before you trust it.

  python judge.py replies.json --out judged.json

replies.json: {"<test id>": {"reply": "...", "pages": ["<chunk name>", ...]}, ...}  (pages = the chunks the app put in the prompt)
"""
import argparse, contextlib, io, json, pathlib, re, sys
HERE = pathlib.Path(__file__).parent
ap = argparse.ArgumentParser(); ap.add_argument("replies"); ap.add_argument("--out", required=True)
ap.add_argument("--tests", default=str(HERE / "tests12.json")); ap.add_argument("--app", default=str(HERE))
args = ap.parse_args()
replies = json.load(open(args.replies))
sys.path.insert(0, str(pathlib.Path(args.app).resolve())); import os; os.chdir(args.app)
import app, lancedb   # noqa: E402
TEXT = {r["chunk"]: r["text"] for r in lancedb.connect(app.DB_PATH).open_table(app.TABLE).to_arrow().select(["chunk", "text"]).to_pylist()}
RULES = app.read("rules.md"); JUDGE = (HERE / "judge.md").read_text().strip()
tests = {t["id"]: t for t in json.load(open(args.tests))["items"]}
out, tin, tout = {}, 0, 0
for tid, r in replies.items():
    t = tests[tid]
    chat = "\n".join(("Customer: " if m["role"] == "user" else "Assistant: ") + m["content"] for m in t["turns"]) + "\nCustomer: " + t["question"]
    pages = "\n\n".join(f"{name}\n{TEXT.get(name, '(not found)')}" for name in r["pages"]) + "\n\nShop rules:\n" + RULES
    text = (f"Chat:\n{chat.strip()}\n\nRight answer: {t['answer'] or 'No page answers this.'}\n"
            f"Conditions to keep: {', '.join(t.get('must_keep') or []) or 'none'}\n\nPages the assistant was given:\n{pages}\n\nReply:\n{r['reply']}")
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        said = app.ask_model(JUDGE, text)
    for a, b in re.findall(r"usage: (\d+) prompt tokens, (\d+) reply tokens", log.getvalue()):
        tin += int(a); tout += int(b)
    m = re.search(r"\{.*\}", said, re.S)
    try:
        g = json.loads(m.group()) if m else {}
    except json.JSONDecodeError:
        g = {}
    out[tid] = {"right": g.get("right"), "faithful": g.get("faithful"), "reason": g.get("reason"), "raw": said}
    print(f"{tid}  right {g.get('right')}  faithful {g.get('faithful')}  | {g.get('reason')}", flush=True)
json.dump({"judge": app.LLM_MODEL, "tokens_in": tin, "tokens_out": tout, "grades": out}, open(args.out, "w"), indent=1, ensure_ascii=False)
print(f"judged {len(out)} replies · {tin} + {tout} tokens · {app.LLM_MODEL}")
