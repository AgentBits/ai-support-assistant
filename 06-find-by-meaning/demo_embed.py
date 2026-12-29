"""Look inside meaning search: a whole vector, a cosine worked by hand, every chunk's score, and a 2-D map.

Python only, no packages, like the app. It uses app.py's own chunks, embed() and similarity(), and the same
LLM_* / EMBED_* settings, so every number is what the app computes.
Run it with:  python3 demo_embed.py                       (the video's question)
              python3 demo_embed.py "Can I return a gift card?"
              add  --out out.json  to save everything
"""
import json
import math
import random
import sys

import app

args = sys.argv[1:]
out_path = None
if "--out" in args:
    out_path = args.pop(args.index("--out") + 1)
    args.remove("--out")
QUESTION = args[0] if args else "Is there a fee to post them back?"


def unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def top_directions(rows, k=2, steps=200):
    """The k directions along which the rows spread out most (what PCA finds), by power iteration."""
    dims, found = len(rows[0]), []
    random.seed(7)
    for _ in range(k):
        v = unit([random.random() - .5 for _ in range(dims)])
        for _ in range(steps):
            proj = [sum(r[j] * v[j] for j in range(dims)) for r in rows]          # how far each row lies along v
            w = [sum(proj[i] * rows[i][j] for i in range(len(rows))) for j in range(dims)]
            for f in found:                                                      # stay at right angles to earlier ones
                d = sum(w[j] * f[j] for j in range(dims))
                w = [w[j] - d * f[j] for j in range(dims)]
            v = unit(w)
        found.append(v)
    return found


if __name__ == "__main__":
    names = [name for name, _ in app.CHUNKS]
    vectors = app.embed([text for _, text in app.CHUNKS])
    q = app.embed([QUESTION])[0]
    scores = [app.similarity(q, v) for v in vectors]
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    best = order[0]
    a, b = q, vectors[best]
    products = [x * y for x, y in zip(a, b)]
    worked = {"first_products": [[round(x, 4), round(y, 4), round(x * y, 5)] for x, y in zip(a[:5], b[:5])],
              "dot": sum(products), "length_q": math.sqrt(sum(x * x for x in a)), "length_chunk": math.sqrt(sum(y * y for y in b))}
    worked["cosine"] = worked["dot"] / (worked["length_q"] * worked["length_chunk"])
    # 2-D map: unit vectors, centred on their average, along the two directions they spread most
    U = [unit(v) for v in vectors]
    mean = [sum(col) / len(U) for col in zip(*U)]
    C = [[x - m for x, m in zip(r, mean)] for r in U]
    d1, d2 = top_directions(C)
    pos = [[sum(r[j] * d1[j] for j in range(len(r))), sum(r[j] * d2[j] for j in range(len(r)))] for r in C]
    qc = [x - m for x, m in zip(unit(q), mean)]
    qpos = [sum(qc[j] * d1[j] for j in range(len(qc))), sum(qc[j] * d2[j] for j in range(len(qc)))]
    bins = [0] * 10
    for s in scores:
        bins[min(9, int(s * 10))] += 1
    result = {"model": app.EMBED_MODEL, "question": QUESTION, "dimensions": len(q), "question_vector": q,
              "chunks": len(names), "scores": [{"chunk": names[i], "score": scores[i]} for i in order],
              "top5": [names[i] for i in order[:5]], "best": names[best], "best_text": app.CHUNKS[best][1], "best_vector": vectors[best],
              "worked": worked, "histogram_tenths": bins, "map": {"chunks": pos, "question": qpos, "names": names}}
    print(f'"{QUESTION}" → a vector of {len(q)} numbers from {app.EMBED_MODEL}: {[round(x, 3) for x in q[:6]]} …')
    print(f"\nscored against all {len(names)} chunks; the top 5:")
    for i in order[:5]:
        print(f"  {scores[i]:.4f}  {names[i]}")
    print(f"\ncosine for the best chunk, by hand: dot {worked['dot']:.4f} ÷ ({worked['length_q']:.4f} × "
          f"{worked['length_chunk']:.4f}) = {worked['cosine']:.4f}   (the app: {scores[best]:.4f})")
    print("scores by tenth (0.0–0.1 … 0.9–1.0):", bins)
    if out_path:
        json.dump(result, open(out_path, "w"), indent=1)
