# The drawings in video 7, made from our own table. Run after index.py:  python demo_hnsw.py
# Data for teaching video 7: a real row, every row's similarity to a question, 2-D positions,
# and a small HNSW (our own code, same algorithm idea) built on the 83 real vectors, with real search paths.
import json, math, random, sys
import numpy as np, lancedb
sys.path.insert(0, '.')
from index import embed
t = lancedb.connect('vectordb').open_table('chunks')
rows = t.to_arrow().to_pylist()
V = np.array([r['vector'] for r in rows], dtype=np.float64)
U = V / np.linalg.norm(V, axis=1, keepdims=True)
out = {'n': len(rows), 'columns': t.schema.names, 'schema': str(t.schema)}
r0 = next(r for r in rows if 'Returning shoes' in r['chunk'])
out['row'] = {k: (v if k != 'vector' else [round(x, 4) for x in v]) for k, v in r0.items()}
# 2-D positions for drawing (PCA of the unit vectors)
C = U - U.mean(0); _, _, Vt = np.linalg.svd(C, full_matrices=False); P = C @ Vt[:2].T
P = (P - P.min(0)) / (P.max(0) - P.min(0))
out['pts'] = [{'chunk': r['chunk'], 'type': r['type'], 'x': round(float(p[0]), 4), 'y': round(float(p[1]), 4)} for r, p in zip(rows, P)]
Q = ["Is there a fee to post them back?", "How long does delivery to Canada take?", "Can I return a gift card?", "Which payment methods do you take?", "Where is my parcel?", "Do you offer free delivery?", "How do I get my money back?", "My shoes are too small. Can I swap them for a bigger size?"]
qv = np.array(embed(Q), dtype=np.float64); qv /= np.linalg.norm(qv, axis=1, keepdims=True)
out['sims'] = {q: [round(float(s), 4) for s in U @ v] for q, v in zip(Q, qv)}
# --- a small HNSW, our own code ---
random.seed(7); M, M0, EFC = 4, 8, 16; mL = 1 / math.log(M)
dist = lambda a, b: 1 - float(U[a] @ U[b])
qdist = lambda q, b: 1 - float(q @ U[b])
level = [int(-math.log(1 - random.random()) * mL) for _ in rows]
G = [dict() for _ in range(max(level) + 1)]   # layer -> node -> neighbours
entry = None
def search_layer(df, eps, ef, lay):
    vis = set(eps); cand = sorted((df(e), e) for e in eps); best = list(cand); steps = []
    while cand:
        d, c = cand.pop(0)
        if d > best[-1][0] and len(best) >= ef: break
        for nb in G[lay].get(c, []):
            if nb in vis: continue
            vis.add(nb); dn = df(nb); steps.append([c, nb, round(1 - dn, 4)])
            if len(best) < ef or dn < best[-1][0]:
                cand.append((dn, nb)); cand.sort(); best.append((dn, nb)); best.sort(); best = best[:ef]
    return best, steps
for i in range(len(rows)):
    for l in range(level[i] + 1): G[l][i] = []
    if entry is None: entry = i; continue
    eps = [entry]
    for l in range(level[entry], level[i], -1):
        if l in range(len(G)) and entry in G[l]: eps = [search_layer(lambda b: dist(i, b), eps, 1, l)[0][0][1]]
    for l in range(min(level[i], level[entry]), -1, -1):
        best, _ = search_layer(lambda b: dist(i, b), eps, EFC, l)
        mm = M0 if l == 0 else M
        nbs = [b for _, b in best[:mm]]; G[l][i] = nbs
        for b in nbs:
            G[l][b].append(i)
            if len(G[l][b]) > mm: G[l][b] = sorted(G[l][b], key=lambda x: dist(b, x))[:mm]
        eps = [b for _, b in best]
    if level[i] > level[entry]: entry = i
out['hnsw'] = {'M': M, 'M0': M0, 'efc': EFC, 'level': level, 'entry': entry, 'top': max(level),
               'edges': [[[a, b] for a, nb in G[l].items() for b in nb if a < b or a not in G[l].get(b, [])] for l in range(len(G))]}
def hsearch(q, ef):
    eps = [entry]; path = []
    for l in range(level[entry], 0, -1):
        best, steps = search_layer(lambda b: qdist(q, b), eps, 1, l); path.append({'layer': l, 'from': eps[0], 'steps': steps, 'to': best[0][1]}); eps = [best[0][1]]
    best, steps = search_layer(lambda b: qdist(q, b), eps, ef, 0); path.append({'layer': 0, 'from': eps[0], 'steps': steps, 'result': [b for _, b in best]})
    return path, len({s[1] for p in path for s in p['steps']} | {entry})
res = {}
for q, v in zip(Q, qv):
    exact = [int(i) for i in np.argsort(-(U @ v))[:5]]
    r = {'exact5': exact}
    for ef in (1, 5):
        path, checked = hsearch(v, ef); r[f'ef{ef}'] = {'path': path, 'checked': checked, 'top1': path[-1]['result'][0]}
    res[q] = r
out['hsearch'] = res
json.dump(out, open('demo.json', 'w'), ensure_ascii=False)
print('levels:', {l: level.count(l) for l in set(level)}, 'entry', entry)
for q, r in res.items(): print(q[:40], 'exact1', r['exact5'][0], 'ef1', r['ef1']['top1'], r['ef1']['checked'], 'ef5', r['ef5']['top1'], r['ef5']['checked'])
