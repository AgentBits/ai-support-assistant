"""Look inside keyword and hybrid search: the keyword index, BM25 worked by hand, and the two ways to merge lists.

It opens the table that index.py saved and uses the same searches as app.py, so every number is what the app sees.
Run it with:  python demo_words.py                                   (the video's question)
              python demo_words.py "Is there a fee to post them back?" --answer "free return label"
              add  --out out.json  to save everything
"""
import json
import math
import re
import sys

import lancedb
from lancedb.rerankers import LinearCombinationReranker, RRFReranker

from index import DB_PATH, TABLE, embed

args = sys.argv[1:]
opts = {}
for flag in ("--out", "--answer"):
    if flag in args:
        opts[flag] = args.pop(args.index(flag) + 1)
        args.remove(flag)
QUESTION = args[0] if args else "How much is the BK-2230?"
ANSWER = opts.get("--answer", "BK-2230")   # text that only the chunk with the answer contains
K1, B, RRF_K, TOP = 1.2, 0.75, 60, 5        # BM25's usual settings (LanceDB uses them), RRF's constant, TOP_CHUNKS


def words(text):
    """Split a text the way the keyword index does: lower case, letters and digits only, so BK-2230 becomes bk and 2230."""
    return re.findall(r"[0-9a-z]+", text.lower())


def alike(a, b):
    """Spelled the same up to the last two letters of the shorter word, like shoe and shoes, delivery and deliveries."""
    n = min(len(a), len(b))
    return a == b or (n >= 4 and a[:n - 2] == b[:n - 2] and not a.isdigit())


def short(name):
    return name.replace("source/site/", "").replace("source/pdf/", "")


if __name__ == "__main__":
    table = lancedb.connect(DB_PATH).open_table(TABLE)
    rows = table.to_arrow().select(["chunk", "text"]).to_pylist()
    names = [r["chunk"] for r in rows]
    answer = next(r["chunk"] for r in rows if ANSWER.lower() in r["text"].lower())

    # Ask the index for every word in our chunks, one at a time. A word it never finds was left out (a stop word,
    # very common). The index also cuts words to their stem (waterproofing → waterproof). We count two words as one
    # stem when they are spelled alike up to the last two letters of the shorter one and the index gives exactly the
    # same chunks and scores for each. The BM25 check below shows LanceDB's own score next to ours, so a miss shows.
    vocab = sorted({w for r in rows for w in words(r["text"])})
    found = {w: tuple((x["chunk"], round(x["_score"], 6)) for x in table.search(w, query_type="fts").limit(len(rows)).to_list())
             for w in vocab}
    dropped = {w for w in vocab if not found[w]}
    stem = {}
    for w in vocab:
        if w not in dropped:
            stem[w] = next(v for v in vocab if found[v] == found[w] and alike(v, w))   # the group's first word stands for it
    docs = [[stem[w] for w in words(r["text"]) if w not in dropped] for r in rows]
    avg = sum(map(len, docs)) / len(docs)
    q_all = words(QUESTION)
    q_kept = list(dict.fromkeys(stem.get(w, w) for w in q_all if w not in dropped))
    same = {w: sorted(v for v in vocab if stem.get(v) == w) for w in q_kept}

    # The keyword index: each kept word of the question, and the chunks that contain it.
    index = {w: [[names[i], d.count(w)] for i, d in enumerate(docs) if w in d] for w in q_kept}

    # BM25 by hand, for every chunk that holds at least one of the words.
    def bm25(i):
        parts = []
        for w in q_kept:
            n, tf = len(index[w]), docs[i].count(w)
            if not tf:
                continue
            idf = math.log(1 + (len(docs) - n + 0.5) / (n + 0.5))                  # rare words count more
            norm = 1 - B + B * len(docs[i]) / avg                                    # long chunks count a little less
            parts.append({"word": w, "chunks_with_word": n, "idf": idf, "tf": tf, "length": len(docs[i]),
                          "length_factor": norm, "score": idf * tf * (K1 + 1) / (tf + K1 * norm)})
        return parts

    lance_kw = table.search(QUESTION, query_type="fts").limit(len(rows)).to_list()
    keyword = [{"chunk": r["chunk"], "lance": r["_score"], "ours": sum(p["score"] for p in bm25(names.index(r["chunk"]))),
                "parts": bm25(names.index(r["chunk"]))} for r in lance_kw]

    vec = embed([QUESTION])[0]
    meaning = [{"chunk": r["chunk"], "score": 1 - r["_distance"]}
               for r in table.search(vec).distance_type("cosine").limit(len(rows)).to_list()]

    # Reciprocal rank fusion by hand: each list's top 5; a chunk gets 1 / (60 + rank) from each list it is in.
    m5, k5 = [r["chunk"] for r in meaning[:TOP]], [r["chunk"] for r in keyword[:TOP]]
    rrf = []
    for c in dict.fromkeys(m5 + k5):
        rm = m5.index(c) + 1 if c in m5 else None
        rk = k5.index(c) + 1 if c in k5 else None
        rrf.append({"chunk": c, "meaning_rank": rm, "keyword_rank": rk,
                    "points": (1 / (RRF_K + rm) if rm else 0) + (1 / (RRF_K + rk) if rk else 0)})
    rrf.sort(key=lambda r: -r["points"])   # equal points keep the order above: the meaning list first, as LanceDB does

    # Weighted scores by hand: rescale each list's top 5 to 0..1 ((score - lowest) / (highest - lowest)), then
    # 0.7 x meaning + 0.3 x keyword; a chunk missing from a list gets 0 for it. (LanceDB rescales distances; for our
    # vectors of length 1 the distance is 2 - 2 x cosine, so that is the same as rescaling the cosine.)
    def rescale(lst):
        top = lst[:TOP]
        lo, hi = min(r["score"] for r in top), max(r["score"] for r in top)
        return {r["chunk"]: ((r["score"] - lo) / (hi - lo) if hi > lo else 1.0) for r in top}
    mn = rescale(meaning)
    kn = rescale([{"chunk": r["chunk"], "score": r["lance"]} for r in keyword])
    weighted_hand = sorted(({"chunk": c, "meaning": mn.get(c), "keyword": kn.get(c),
                             "score": 0.7 * mn.get(c, 0) + 0.3 * kn.get(c, 0)} for c in dict.fromkeys(m5 + k5)),
                           key=lambda r: -r["score"])

    def hybrid(reranker):
        s = table.search(query_type="hybrid").vector(vec).text(QUESTION).rerank(reranker).limit(TOP)
        return [{"chunk": r["chunk"], "score": r["_relevance_score"]} for r in s.to_list()]

    lance_rrf, weighted = hybrid(RRFReranker()), hybrid(LinearCombinationReranker())

    ordinal = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
    rank_of = lambda lst, c: next((i + 1 for i, r in enumerate(lst) if r["chunk"] == c), None)
    print(f'"{QUESTION}"  ·  the chunk with the answer: {short(answer)}')
    terms = len(set(stem.values()))
    print(f"\nkeyword index: {terms} different words (stems) kept in {len(rows)} chunks; "
          f"{len(dropped)} common words left out")
    print("question words:", " ".join(w if w in q_kept else f"({w})" for w in q_all), "   (left out in brackets)")
    for w in q_kept:
        alias = f" (also {', '.join(v for v in same[w] if v != w)})" if len(same[w]) > 1 else ""
        print(f"  {w + alias:8} → " + (", ".join(f"{short(c)} ×{tf}" for c, tf in index[w]) or "no chunk"))
    print(f"\nBM25 by hand (k1 {K1}, b {B}, {len(rows)} chunks, average length {avg:.1f} words)")
    for r in keyword[:TOP]:
        terms = " + ".join(f"{p['word']} {p['score']:.3f}" for p in r["parts"])
        print(f"  {r['ours']:.3f} = {terms:30} LanceDB {r['lance']:.3f}  {short(r['chunk'])}")
    print(f"\nmeaning: the answer chunk is {ordinal(rank_of(meaning, answer))} of {len(rows)}; top 5:")
    for r in meaning[:TOP]:
        print(f"  {r['score']:.3f}  {short(r['chunk'])}")
    print(f"\nkeyword: the answer chunk is {ordinal(rank_of(keyword, answer)) if rank_of(keyword, answer) else 'not found'}")
    print("\nreciprocal rank fusion by hand (1 / (60 + rank) from each list):")
    for r in rrf:
        f = lambda rk: f"1/(60+{rk})" if rk else "—"
        print(f"  {r['points']:.4f} = {f(r['meaning_rank']):9} + {f(r['keyword_rank']):9} {short(r['chunk'])}")
    print("LanceDB hybrid (RRF):     ", ", ".join(f"{short(r['chunk'])} {r['score']:.4f}" for r in lance_rrf))
    print("\nweighted by hand (each list rescaled to 0..1, then 0.7 x meaning + 0.3 x keyword):")
    for r in weighted_hand[:TOP]:
        f = lambda v: f"{v:.3f}" if v is not None else "  —  "
        print(f"  {r['score']:.3f} = 0.7 x {f(r['meaning'])} + 0.3 x {f(r['keyword'])}  {short(r['chunk'])}")
    print("LanceDB weighted (0.7 meaning, 0.3 keyword):", ", ".join(f"{short(r['chunk'])} {r['score']:.3f}" for r in weighted))
    if "--out" in opts:
        json.dump({"question": QUESTION, "answer": answer, "chunks": len(rows), "kept_words": len(set(stem.values())), "same_stem": same,
                   "dropped": sorted(dropped), "q_all": q_all, "q_kept": q_kept, "index": index, "avg_length": avg,
                   "k1": K1, "b": B, "keyword": keyword, "meaning": meaning, "rrf": rrf, "lance_rrf": lance_rrf,
                   "weighted": weighted, "weighted_hand": weighted_hand, "texts": {r["chunk"]: r["text"] for r in rows}}, open(opts["--out"], "w"), indent=1)
