"""Cut the terms of sale four ways, and see where the gift card answer lands and how it ranks. Python only.

It uses app.py's own chunk(), words() and scoring, with different settings, so the ranks are the app's ranks.
  fixed size     every CHUNK_SIZE words, headings ignored, no overlap
  by heading     one chunk per section
  ours           headings first, then CHUNK_SIZE-word pieces with CHUNK_OVERLAP words of overlap (the app's way)
  by sentence    whole sentences, packed until the next one would pass CHUNK_SIZE words
Run it with:  python3 demo_chunk.py              (prints a summary)
              python3 demo_chunk.py out.json     (also saves every chunk)
"""
import json
import re
import sys

import app

QUESTION = "Can I return a gift card?"
ANSWER = "Gift cards cannot be returned"
TERMS = app.HERE / "docs/terms-of-sale.md"


def ranked(chunks, question):
    """The app's scoring: count the question's words in each chunk; Python's sort keeps the original order on ties."""
    asked = app.words(question)
    scored = sorted(((len(asked & app.words(text)), name, text) for name, text in chunks), key=lambda s: -s[0])
    return [(n, name, text, sorted(asked & app.words(text))) for n, name, text in scored]


def all_chunks(size, overlap, headings=True, terms_way=None):
    app.CHUNK_SIZE, app.CHUNK_OVERLAP = size, overlap
    out = []
    for path in sorted((app.HERE / "docs").glob("*.md")):
        source, text = app.load(path)
        if path == TERMS and terms_way:
            out += terms_way(source, text)
        else:
            out += app.chunk(source, text if headings else text.replace("\n## ", "\n"))
    return out


def fixed(source, text, size=80):
    title, _, body = text.partition("\n")
    w = re.sub(r"^## ", "", body, flags=re.M).split()
    return [(f"{source} · words {i + 1}-{min(i + size, len(w))}", title + "\n" + " ".join(w[i:i + size])) for i in range(0, len(w), size)]


def by_sentence(source, text, size=80):
    title, _, body = text.partition("\n")
    sents = re.split(r"(?<=[.!?])\s+", re.sub(r"^## .*$", "", body, flags=re.M).replace("\n", " ").strip())
    out, cur = [], []
    for s in sents:
        if cur and len(" ".join(cur + [s]).split()) > size:
            out.append(" ".join(cur)); cur = []
        cur.append(s)
    out.append(" ".join(cur))
    return [(f"{source} · sentences, piece {i + 1}", title + "\n" + c) for i, c in enumerate(out)]


def report(label, chunks):
    terms = [c for c in chunks if c[0].startswith("source/pdf/terms-of-sale.pdf")]
    r = ranked(chunks, QUESTION)
    hit = next(i for i, x in enumerate(r, 1) if ANSWER in x[2])
    mid = sum(1 for _, t in terms if not t.rstrip().endswith((".", "?", "!")))
    sizes = [len(t.partition("\n")[2].split()) for _, t in terms]
    return {"way": label, "terms_chunks": len(terms), "sizes": sizes, "ends_mid_sentence": mid,
            "answer_chunk": r[hit - 1][1], "answer_text": r[hit - 1][2], "answer_rank": hit, "answer_shared": r[hit - 1][3],
            "answer_score": r[hit - 1][0], "top_score": r[0][0], "all_chunks": len(chunks),
            "terms": [{"name": n, "text": t} for n, t in terms]}


if __name__ == "__main__":
    ways = [report("fixed size, 80 words", all_chunks(80, 0, terms_way=fixed)),
            report("by heading", all_chunks(100000, 0)),
            report("ours: headings, then 80 words, 20 overlap", all_chunks(80, 20)),
            report("by sentence, up to 80 words", all_chunks(80, 20, terms_way=by_sentence))]
    extra = {"no overlap (80, 0)": report("ours, no overlap", all_chunks(80, 0)),
             "40 words (40, 10)": report("ours, 40 words", all_chunks(40, 10)),
             "150 words (150, 30)": report("ours, 150 words", all_chunks(150, 30))}
    print(f'"{QUESTION}" · the answer: "{ANSWER}."\n')
    for w in ways + list(extra.values()):
        print(f"{w['way']:<45} terms: {w['terms_chunks']:2} chunks, {w['ends_mid_sentence']:2} end mid-sentence · "
              f"answer chunk ranks {w['answer_rank']:3} (shares {', '.join(w['answer_shared']) or 'nothing'})")
    if len(sys.argv) > 1:
        json.dump({"question": QUESTION, "answer": ANSWER, "ways": ways, "extra": extra}, open(sys.argv[1], "w"), indent=1)
