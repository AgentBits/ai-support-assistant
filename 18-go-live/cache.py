"""Video 16: a semantic cache. A question close enough in meaning to one already answered gets the same answer back:
no search, no model call. Close enough = the cosine similarity of the two questions' embeddings is THRESHOLD or more.
An answer that used a customer's private note is kept for that customer only (video 14). Every answer is stored with the
index version it came from, and lookup() skips it once the index has a newer version (video 13: the pages may have changed).
The app checks for a new version on every question (app.py, index_changed(): one look at vectordb/history.json, which
index.py rewrites on every update) and reopens the table, so search and the cache both see the new pages."""
import math

from index import embed

entries = []   # one per answered question: its vector, the question, the reply, its Sources line, who may get it, index version


def similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def lookup(question, user, version, threshold, log, info=None):
    """The closest earlier answer this user may get, if it is close enough. Returns (entry or None, the question's vector)."""
    vector = embed([question], query=True)[0]
    best, score, private, stale = None, 0.0, 0, 0
    for e in entries:
        if e["version"] != version:
            stale += 1   # answered from an older index: the pages may have changed since
            continue
        if e["only_for"] not in (None, user):
            private += 1   # used another customer's note: never theirs to see
            continue
        s = similarity(vector, e["vector"])
        if s > score:
            best, score = e, s
    skipped = (f" · skipped {private} private answer(s) of other customers" if private else "") + \
              (f" · skipped {stale} answer(s) from an older index (now version {version})" if stale else "")
    if info is not None:   # video 18: the trace keeps what the cache found
        info.update(hit=bool(best and score >= threshold), score=round(score, 3), matched=best["question"] if best else None)
    if best and score >= threshold:
        log(f"cache: HIT {score:.3f} · {question!r} got the answer to {best['question']!r}"
            f" ({'for ' + best['only_for'] + ' only' if best['only_for'] else 'shared'}){skipped}")
        return best, vector
    log(f"cache: miss · best {score:.3f}" + (f" ({best['question']!r})" if best else "") + skipped)
    return None, vector


def store(vector, question, reply, sources, only_for, version, log):
    """Keep an answer. only_for = the customer whose note it used (only they may get it back), or None (anyone)."""
    entries.append(dict(vector=vector, question=question, reply=reply, sources=sources, only_for=only_for, version=version))
    log(f"cache: stored {question!r} · " + (f"used {only_for}'s private note, so only for {only_for}" if only_for else "shared with everyone"))
