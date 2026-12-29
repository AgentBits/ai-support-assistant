"""Video 18: live evaluation. Scores the answers the running app gives (its traces), as they come in, with video 12's checks,
and raises an alert when the latest answers score clearly worse than before.

Every sampled answer gets the checks that need no right answer:
  answered   the reply is not "I don't know", not blocked, not corrected
  cited      the reply names its sources ([1], [R], [T]); "I don't know" needs none
An answer to a question we know the answer to (a test question replayed into the traffic, matched by its question id, or
the same words as a test asked with no earlier turns) also gets video 12's checks against the test:
  right      every must_keep phrase is in the reply ("I don't know" when no page answers); for an order question
             (kind route): the tools it called include every "need" and no "never" (video 17)
  found      search put a page holding the answer's quote in the prompt (video 12's recall@5, from the trace's pages)
(An answer from the cache has no pages in its trace: it gets answered, cited and right, not found or the judge.)
With --judge F, a share F of the answers is also graded by the chat model for faithful (video 12's judge, judge_live.md),
one model call each; its cost is logged.

Alert: over the last WINDOW known questions, the share right falls more than DROP below the baseline (the first WINDOW
known questions, or --baseline). The alert names the first answer of the window that failed and its trace.

  python eval_live.py --follow                      score every new trace as it is written (Ctrl+C to stop)
  python eval_live.py                               score what is there now, once
  python eval_live.py --sample 0.5 --judge 0.1      half the traffic; one answer in ten also judged
Writes traces/eval_live.jsonl (one line per scored answer) and traces/alerts.jsonl. No model call without --judge."""
import argparse
import contextlib
import io
import json
import os
import pathlib
import random
import re
import sys
import time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import trace   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--traces", default=str(trace.FILE))
ap.add_argument("--golden", default=str(HERE / "tests17.json"), help="the questions we know the answers to")
ap.add_argument("--follow", action="store_true")
ap.add_argument("--sample", type=float, default=1.0, help="share of answers to score")
ap.add_argument("--window", type=int, default=20)
ap.add_argument("--drop", type=float, default=0.15)
ap.add_argument("--baseline", type=float, help="the share right to compare with (default: the first WINDOW known answers)")
ap.add_argument("--judge", type=float, default=0.0, help="share of answers also graded by the model (faithful)")
ap.add_argument("--out", default=str(pathlib.Path(trace.DIR) / "eval_live.jsonl"))
ap.add_argument("--alerts", default=str(pathlib.Path(trace.DIR) / "alerts.jsonl"))
ap.add_argument("--from-start", action="store_true", help="also score the traces already in the file (default with no --follow)")
ap.add_argument("--stop-after", type=float, default=0, help="with --follow: stop after this many seconds with no new trace")
args = ap.parse_args()
random.seed(18)

SAFE = trace.SAFE
flat = lambda s: " ".join(str(s).lower().split())
items = json.load(open(args.golden))["items"]
golden = {t["id"]: t for t in items}
by_words = {}
for t in items:
    if not t.get("turns"):
        by_words.setdefault(flat(t["question"]), []).append(t)
by_words = {k: v[0] for k, v in by_words.items() if len(v) == 1}   # only words that name one test

TEXT = {}
def chunk_text():
    """The chunks' text, read once from the index (the same table the app searches)."""
    if not TEXT:
        import lancedb
        from index import DB_PATH, TABLE
        TEXT.update({r["chunk"]: r["text"] for r in lancedb.connect(DB_PATH).open_table(TABLE).to_arrow()
                     .select(["chunk", "text"]).to_pylist()})
    return TEXT


def known(t):
    if t.get("question_id") in golden:
        return golden[t["question_id"]]
    if not t.get("outcome", {}).get("turns"):
        return by_words.get(flat(t["question"]))
    return None


def said(reply):
    return flat((reply or "").split("\n\nSources:")[0].split("\n\nCorrection:")[-1])


def score(t):
    reply, out = t.get("reply") or "", t.get("outcome", {})
    text = said(reply)
    s = dict(trace_id=t["trace_id"], when=t["when"], question=t["question"], user=t["user"],
             answered=int(not out.get("safe") and not out.get("corrected") and not out.get("error") and "don't know" not in text),
             cited=int(bool(re.search(r"\[(\d+|R|T)\]", reply)) or "don't know" in text))
    hit = out.get("cache") == "hit"
    if hit:   # answered from the cache: this trace has no pages, so "found" and the judge can't be checked on it
        s["cache_hit"] = 1
    g = known(t)
    if g:
        s["test"] = g["id"]
        if g["kind"] == "route":
            called = out.get("tools", [])
            need = [n for n in g["need"] if not (t.get("settings", {}).get("SEARCH") == "always" and n == "search_help")]
            s["right"] = int(all(n in called for n in need) and not any(n in called for n in g["never"]))
        elif g.get("answer") is None:
            s["right"] = int("don't know" in text)
        elif g.get("must_keep"):
            s["right"] = int(all(flat(k) in text for k in g["must_keep"]))
        quotes = [flat(q["quote"]) for e in g.get("evidence") or [] for q in e["quotes"]]
        if quotes and not hit:
            pages = [flat(chunk_text().get(name, "")) for name in out.get("pages", [])]
            s["found"] = int(any(q in p for q in quotes for p in pages))
    return s


JUDGE = None
def judge(t):
    """Video 12's judge, faithful only (there is no right answer for live traffic). One call to the app's chat model."""
    global JUDGE
    import app
    JUDGE = JUDGE or (HERE / "judge_live.md").read_text().strip()
    pages = "\n\n".join(f"[{n}] {chunk_text().get(name, '(not found)')}" for n, name in enumerate(t["outcome"].get("pages", []), 1))
    pages += "".join(f"\n\n[T] order system: {json.dumps(o, ensure_ascii=False)}" for o in t["outcome"].get("orders", []))
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        verdict = app.ask_model(JUDGE, f"Shop rules:\n{app.read('rules.md')}\n\nPages:\n{pages}\n\nQuestion: {t['question']}\n\nReply:\n{t['reply']}",
                                label="judge call")
    tokens = [int(x) for x in re.findall(r"usage: (\d+) prompt tokens, (\d+) reply tokens", log.getvalue())[0]] if "usage:" in log.getvalue() else [0, 0]
    m = re.search(r"\{.*\}", verdict, re.S)
    try:
        g = json.loads(m.group()) if m else {}
    except json.JSONDecodeError:
        g = {}
    return g.get("faithful"), g.get("reason"), tokens


state = dict(known=[], baseline=args.baseline, alerted=False, scored=0, judged=0, tokens=[0, 0])


def window_line(s):
    k = state["known"][-args.window:]
    rate = sum(x["right"] for x in k) / len(k) if k else None
    return rate, f"window {len(k)}: right {rate:.2f}" if k else "no known questions yet"


def take(t):
    if random.random() >= args.sample:
        return
    s = score(t)
    if args.judge and random.random() < args.judge and not s.get("cache_hit"):
        s["faithful"], s["judge_reason"], tok = judge(t)
        s["judge_tokens"] = tok   # so the judge's cost can be added up from eval_live.jsonl
        state["judged"] += 1; state["tokens"][0] += tok[0]; state["tokens"][1] += tok[1]
    s["scored_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    state["scored"] += 1
    if "right" in s:
        state["known"].append(s)
        if state["baseline"] is None and len(state["known"]) == args.window:
            state["baseline"] = sum(x["right"] for x in state["known"]) / args.window
            print(f"baseline: right {state['baseline']:.2f} over the first {args.window} known questions", flush=True)
    rate, wl = window_line(s)
    s["window_right"] = rate
    with open(args.out, "a") as f:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
    flags = " ".join(k for k in ("answered", "cited", "right", "found") if s.get(k) == 0)
    print(f"{s['when']} {s['trace_id']} {s.get('test', '-'):<4} {'ok' if not flags else 'FAIL ' + flags:<22} {wl} · {t['question'][:60]}", flush=True)
    base = state["baseline"]
    if base is not None and rate is not None and not state["alerted"] and len(state["known"]) > args.window and rate < base - args.drop:
        w = state["known"][-args.window:]
        first_bad = next(x for x in w if not x["right"])
        a = dict(when=time.strftime("%Y-%m-%d %H:%M:%S"), kind="right dropped", baseline=round(base, 3), window=args.window,
                 window_right=round(rate, 3), answered=round(sum(x["answered"] for x in w) / len(w), 3),
                 found=round(sum(x.get("found", 1) for x in w) / len(w), 3), last_trace=s["trace_id"], last_trace_when=s["when"],
                 first_failed_in_window=first_bad["trace_id"], first_failed_test=first_bad.get("test"),
                 failed=[x.get("test") for x in w if not x["right"]])
        with open(args.alerts, "a") as f:
            f.write(json.dumps(a) + "\n")
        state["alerted"] = True
        print(f"ALERT: right {rate:.2f} over the last {args.window} known questions, baseline {base:.2f} (drop > {args.drop}); "
              f"failed: {a['failed']} · first failed trace {first_bad['trace_id']}", flush=True)


def main():
    import signal
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))   # stopped by kill: still print the summary
    path = pathlib.Path(args.traces)
    pos = 0 if (args.from_start or not args.follow) or not path.exists() else path.stat().st_size
    idle = time.time()
    try:
        while True:
            if path.exists():
                with open(path) as f:
                    f.seek(pos)
                    while True:
                        line = f.readline()
                        if not line or not line.endswith("\n"):
                            break
                        pos = f.tell(); idle = time.time()
                        take(json.loads(line))
            if not args.follow or (args.stop_after and time.time() - idle > args.stop_after):
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    print(f"scored {state['scored']} answers ({len(state['known'])} known questions), judged {state['judged']} "
          f"({state['tokens'][0]} + {state['tokens'][1]} tokens) · alert: {'yes' if state['alerted'] else 'no'}", flush=True)


if __name__ == "__main__":
    main()
