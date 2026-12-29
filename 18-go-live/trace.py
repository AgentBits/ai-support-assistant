"""Video 18: one trace per question. Every step the app takes for one question is recorded with its start and end time:
the question check, the rewrite, the cache, the search and the re-ranker, the page check, each model call (with its tokens and
cost), each tool call and its result, the code check and the answer check. When the reply has been sent, the whole trace is
written as one JSON line to traces/traces.jsonl, with its trace id and the question id (if the page or a test sent one).
The log still has its lines; the trace keeps them too (log_lines), so the two can be compared.
GET /traces lists the latest traces; /traces/<id> shows one question as a timeline (where the seconds went).
Feedback (POST /feedback, the thumbs on the chat page) is kept in traces/feedback.jsonl with the trace id it is about."""
import contextlib
import contextvars
import html
import json
import os
import pathlib
import threading
import time
import urllib.error
import uuid

HERE = pathlib.Path(__file__).parent
DIR = pathlib.Path(os.environ.get("TRACE_DIR", str(HERE / "traces")))
FILE, FEEDBACK = DIR / "traces.jsonl", DIR / "feedback.jsonl"
PRICE = (float(os.environ.get("PRICE_IN", "0.10")), float(os.environ.get("PRICE_OUT", "0.50")))   # $ per 1M tokens (Claude Haiku 5.5)
MASK = None        # set by app.py: with MASK_PII=on, text in a trace is masked like the log
KEEP = {"trace_id", "question_id", "when", "id", "parent", "start_ms", "end_ms", "ms"}
current = contextvars.ContextVar("trace", default=None)
_lock = threading.Lock()


class Trace:
    def __init__(self, user, question, question_id=None, settings=None):
        self.id = uuid.uuid4().hex[:12]
        self.t0 = time.time()
        self.user, self.question, self.question_id, self.settings = user, question, question_id, settings or {}
        self.steps, self.stack, self.log_lines, self.first_word_ms = [], [], [], None

    def ms(self):
        return round((time.time() - self.t0) * 1000, 1)


def start(user, question, question_id=None, settings=None):
    t = Trace(user, question, question_id, settings)
    current.set(t)
    return t


def describe(e):
    """Video 18: what went wrong, for the trace and the log. For an HTTP error from the model service: its status and the
    first 300 characters of the body it sent back (it names the bad setting, e.g. an unknown model). Never the request
    or its headers, so never the key."""
    detail = getattr(e, "detail", None)
    if detail is None:
        if isinstance(e, urllib.error.HTTPError):
            try:
                body = e.read()[:300].decode("utf-8", "replace")
            except Exception:
                body = ""
            detail = f"HTTP {e.code} {e.reason}: {body}".strip()
        else:
            detail = repr(e)[:300]
        try:
            e.detail = detail   # the body can be read only once: keep it on the error for the next caller
        except AttributeError:
            pass
    return detail


@contextlib.contextmanager
def span(kind, name, **attrs):
    """One step: kind = guard, model, cache, search, rerank, tool...; yields its dict, so the caller can add what it found."""
    t = current.get()
    if t is None:
        yield {}
        return
    s = dict(id=len(t.steps), parent=t.stack[-1] if t.stack else None, kind=kind, name=name, start_ms=t.ms(), **attrs)
    t.steps.append(s)
    t.stack.append(s["id"])
    try:
        yield s
    except Exception as e:
        s["error"] = describe(e)
        raise
    finally:
        s["end_ms"] = t.ms()
        s["ms"] = round(s["end_ms"] - s["start_ms"], 1)
        t.stack.pop()


def usage(s, prompt_tokens, reply_tokens, model):
    """Tokens and cost of one model call, on its step."""
    prompt_tokens, reply_tokens = int(prompt_tokens or 0), int(reply_tokens or 0)
    s.update(model=model, prompt_tokens=prompt_tokens, reply_tokens=reply_tokens,
             cost_usd=round(prompt_tokens * PRICE[0] / 1e6 + reply_tokens * PRICE[1] / 1e6, 7))


def first_word():
    t = current.get()
    if t is not None and t.first_word_ms is None:
        t.first_word_ms = t.ms()


def log_line(line):
    t = current.get()
    if t is not None:
        t.log_lines.append(line)


def _masked(x):
    if MASK is None:
        return x
    if isinstance(x, str):
        return MASK(x)
    if isinstance(x, list):
        return [_masked(v) for v in x]
    if isinstance(x, dict):   # ids and times are never masked (a trace id can look like a phone number)
        return {k: v if k in KEEP else _masked(v) for k, v in x.items()}
    return x


def finish(reply, **outcome):
    """Write the trace: one JSON line. Returns it as a dict."""
    t = current.get()
    if t is None:
        return None
    current.set(None)
    models = [s for s in t.steps if "prompt_tokens" in s]
    by_kind = {}
    for s in t.steps:
        if s["parent"] is None:   # top-level steps only, so nothing is counted twice
            by_kind[s["kind"]] = round(by_kind.get(s["kind"], 0) + s["ms"], 1)
    row = dict(trace_id=t.id, question_id=t.question_id, when=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t.t0)),
               user=t.user, question=t.question, reply=reply, total_ms=t.ms(), first_word_ms=t.first_word_ms,
               model_calls=len(models), prompt_tokens=sum(s["prompt_tokens"] for s in models),
               reply_tokens=sum(s["reply_tokens"] for s in models), cost_usd=round(sum(s["cost_usd"] for s in models), 7),
               ms_by_kind=by_kind, outcome=outcome, settings=t.settings, steps=t.steps, log_lines=t.log_lines)
    row = _masked(row)
    DIR.mkdir(parents=True, exist_ok=True)
    with _lock, open(FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def read_all(path=FILE):
    if not pathlib.Path(path).exists():
        return []
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def find(trace_id, path=FILE):
    return next((t for t in read_all(path) if t["trace_id"] == trace_id), None)


def feedback(trace_id, vote, comment=""):
    """Keep one thumbs up or down, with the trace id it is about. Returns (ok, message)."""
    if vote not in ("up", "down"):
        return False, "vote must be up or down"
    if not find(trace_id):
        return False, "no trace with that id"
    row = dict(when=time.strftime("%Y-%m-%d %H:%M:%S"), trace_id=trace_id, vote=vote, comment=_masked(str(comment)[:500]))
    with _lock, open(FEEDBACK, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return True, "thanks"


def votes(path=FEEDBACK):
    return read_all(path)


SAFE = "I don't know. Please contact the shop to ask."


def suspect(t):
    """For a thumbs down: the first step that most likely made the reply wrong, read from the trace (rules, no model).
    Returns (step id or None, why)."""
    steps = t["steps"]
    out = t.get("outcome", {})
    by = lambda kind, name="": [s for s in steps if s["kind"] == kind and name in s["name"]]
    blocked = [s for s in by("guard") if s.get("ok") is False and s["name"] in ("question check", "answer check", "code check")]
    if blocked:
        s = blocked[0]
        return s["id"], f"the {s['name']} blocked the reply ({s.get('why', '')[:160]}); the reply the model wrote was: {out.get('blocked_reply', '')[:160]}"
    hit = [s for s in by("cache") if s.get("hit")]
    if hit:
        return hit[0]["id"], f"answered from the cache: it got the answer to {hit[0].get('matched')!r} (similarity {hit[0].get('score')})"
    refused = [s for s in by("tool", "look_up_order") if str(s.get("why", "")).startswith("refused")]
    if refused:
        return refused[0]["id"], f"look_up_order refused: {refused[0]['why']}"
    if (t.get("reply") or "").startswith(SAFE) or out.get("safe"):
        searches = by("search")
        tool_searches = [s for s in searches if s.get("by") == "model"]
        s = (tool_searches or searches or [None])[-1]
        if s is None:
            return None, "\"I don't know\" with no search"
        found = ", ".join(f"{n} ({sc})" for n, sc in (s.get("found") or [])[:3])
        removed = [g for g in by("guard", "page check") if g.get("ok") is False]
        if removed:
            return removed[0]["id"], f"\"I don't know\" after the page check removed a page ({removed[0].get('why', '')[:160]})"
        return s["id"], (f"\"I don't know\" after the search for {s.get('query')!r}"
                         + (" (the model's own words, search_help)" if s.get("by") == "model" else "") + f": it found {found}")
    answer = [s for s in by("model") if s["name"].startswith("answer")]
    return (answer[-1]["id"] if answer else None), "the model's answer (no check failed): read the pages it was given"


# --- the viewer (/traces, /traces/<id>)
COLOURS = {"guard": "#c2410c", "model": "#2563c9", "cache": "#7c3aed", "search": "#0f766e", "rerank": "#0d9488", "embed": "#14b8a6",
           "tool": "#b45309", "page": "#64748b"}
STYLE = ("<style>body{font:15px/1.45 system-ui,sans-serif;margin:24px;color:#1b1d23;background:#fff}table{border-collapse:collapse;width:100%}"
         "td,th{padding:4px 8px;border-bottom:1px solid #eee;text-align:left;vertical-align:top}th{font-weight:600}.bar{position:relative;"
         "height:14px;background:#f3f4f6;min-width:320px}.bar i{position:absolute;top:0;height:14px;border-radius:2px}small{color:#5b6072}"
         "code{font-size:13px}a{color:#2563c9}.down{color:#b91c1c;font-weight:600}</style>")


def list_html(limit=50):
    rows = read_all()[-limit:][::-1]
    v = {}
    for f in votes():
        v.setdefault(f["trace_id"], []).append(f["vote"])
    body = "".join(f"<tr><td><a href='/traces/{t['trace_id']}'>{t['trace_id']}</a></td><td>{html.escape(t['when'])}</td>"
                   f"<td>{html.escape(t['user'])}</td><td>{html.escape(t['question'][:90])}</td><td>{t['total_ms'] / 1000:.2f} s</td>"
                   f"<td>{t['model_calls']}</td><td>${t['cost_usd']:.5f}</td>"
                   f"<td class='{'down' if 'down' in v.get(t['trace_id'], []) else ''}'>{' '.join('👍' if x == 'up' else '👎' for x in v.get(t['trace_id'], []))}</td></tr>"
                   for t in rows)
    return (f"<!doctype html><meta charset='utf-8'><title>Traces</title>{STYLE}<h1>Traces</h1><p><small>the latest {len(rows)} questions, "
            f"newest first</small></p><table><tr><th>trace</th><th>when</th><th>user</th><th>question</th><th>total</th>"
            f"<th>model calls</th><th>cost</th><th>feedback</th></tr>{body}</table>")


def timeline_html(t):
    total = max(t["total_ms"], 1)
    depth = {}
    for s in t["steps"]:
        depth[s["id"]] = 0 if s["parent"] is None else depth[s["parent"]] + 1
    fb = [f for f in votes() if f["trace_id"] == t["trace_id"]]
    sus = suspect(t) if any(f["vote"] == "down" for f in fb) else (None, "")

    HIGHLIGHT = ' style="background:#fef2f2"'

    def detail(s):
        keys = [k for k in s if k not in ("id", "parent", "kind", "name", "start_ms", "end_ms", "ms") and s[k] is not None]   # no value: left out
        return "; ".join(f"{k}: {html.escape(json.dumps(s[k], ensure_ascii=False)[:220])}" for k in keys)
    rows = "".join(
        f"<tr{HIGHLIGHT if s['id'] == sus[0] else ''}><td style='padding-left:{8 + 18 * depth[s['id']]}px'>"
        f"<b>{html.escape(s['kind'])}</b> {html.escape(s['name'])}</td><td>{s['start_ms']:.0f}</td><td>{s['ms']:.0f}</td>"
        f"<td><div class='bar'><i style='left:{100 * s['start_ms'] / total:.2f}%;width:{max(0.4, 100 * s['ms'] / total):.2f}%;"
        f"background:{COLOURS.get(s['kind'], '#94a3b8')}'></i></div></td><td><small><code>{detail(s)}</code></small></td></tr>"
        for s in t["steps"])
    split = " · ".join(f"{k} {v / 1000:.2f} s" for k, v in sorted(t["ms_by_kind"].items(), key=lambda kv: -kv[1]))
    votes_line = " ".join(f"{'👍' if f['vote'] == 'up' else '👎'} {html.escape(f.get('comment') or '')}" for f in fb) or "none"
    return (f"<!doctype html><meta charset='utf-8'><title>Trace {t['trace_id']}</title>{STYLE}<p><a href='/traces'>all traces</a></p>"
            f"<h1>{html.escape(t['question'])}</h1><p>{html.escape(t['user'])} · {t['when']} · trace <code>{t['trace_id']}</code>"
            f"{' · question ' + html.escape(str(t['question_id'])) if t.get('question_id') else ''}</p>"
            f"<p><b>Reply:</b> {html.escape(t['reply'] or '')}</p>"
            f"<p>total {t['total_ms'] / 1000:.2f} s · first words {((t['first_word_ms'] or 0) / 1000):.2f} s · {t['model_calls']} model calls · "
            f"{t['prompt_tokens']} + {t['reply_tokens']} tokens · ${t['cost_usd']:.5f} · {len(t['log_lines'])} log lines</p>"
            f"<p><b>Where the time went:</b> {split}</p><p><b>Feedback:</b> {votes_line}</p>"
            + (f"<p class='down'>First suspect: step {sus[0]}: {html.escape(sus[1])}</p>" if sus[1] else "")
            + f"<table><tr><th>step</th><th>start ms</th><th>ms</th><th>timeline</th><th>what it found</th></tr>{rows}</table>")


def timeline_text(t, width=40):
    """One question as a timeline in plain text: the same steps, times and details as the /traces/<id> page."""
    total = max(t["total_ms"], 1)
    depth, out = {}, []
    out.append(f"{t['question']}  ({t['user']} · {t['when']} · trace {t['trace_id']}"
               + (f" · question {t['question_id']}" if t.get("question_id") else "") + ")")
    out.append(f"Reply: {t['reply']}")
    out.append(f"total {t['total_ms'] / 1000:.2f} s · first words {(t['first_word_ms'] or 0) / 1000:.2f} s · {t['model_calls']} model calls · "
               f"{t['prompt_tokens']} + {t['reply_tokens']} tokens · ${t['cost_usd']:.5f} · {len(t['log_lines'])} log lines")
    out.append("Where the time went: " + " · ".join(f"{k} {v / 1000:.2f} s" for k, v in sorted(t["ms_by_kind"].items(), key=lambda kv: -kv[1])))
    out.append(f"{'step':<36} {'start ms':>8} {'ms':>7}  timeline")
    for s in t["steps"]:
        depth[s["id"]] = 0 if s["parent"] is None else depth[s["parent"]] + 1
        at, n = int(width * s["start_ms"] / total), max(1, int(round(width * s["ms"] / total)))
        detail = "; ".join(f"{k}: {json.dumps(v, ensure_ascii=False)[:160]}" for k, v in s.items()
                           if k not in ("id", "parent", "kind", "name", "start_ms", "end_ms", "ms") and v is not None)   # no value: left out
        name = "  " * depth[s["id"]] + f"{s['kind']} {s['name']}"
        out.append(f"{name:<36} {s['start_ms']:8.0f} {s['ms']:7.0f}  |{' ' * at}{'#' * n}{' ' * max(0, width - at - n)}|  {detail}")
    return "\n".join(out)


if __name__ == "__main__":
    # python trace.py down              every thumbs down, the question, the reply and the first suspect step, read from its trace
    # python trace.py show <trace id>   one question as a timeline in plain text (as /traces/<id>); --file <traces.jsonl> for another file
    import sys
    a = sys.argv[1:]
    if a[:1] == ["show"] and len(a) >= 2:
        t = find(a[1], a[a.index("--file") + 1] if "--file" in a else FILE)
        if not t:
            sys.exit(f"no trace {a[1]}")
        print(timeline_text(t))
        sys.exit(0)
    if a != ["down"]:
        sys.exit("usage: python trace.py down  |  python trace.py show <trace id> [--file traces.jsonl]")
    for f in votes():
        if f["vote"] != "down":
            continue
        t = find(f["trace_id"])
        if not t:
            print(f"{f['when']} trace {f['trace_id']}: not found")
            continue
        step, why = suspect(t)
        where = f"step {step} ({t['steps'][step]['kind']} {t['steps'][step]['name']})" if step is not None else "no step"
        print(f"{f['when']} 👎 trace {t['trace_id']} [{t['user']}] {t['question']}\n  reply: {(t['reply'] or '')[:200]}\n"
              f"  first suspect: {where}: {why}")
