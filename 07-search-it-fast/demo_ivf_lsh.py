# Run after demo_hnsw.py:  python demo_ivf_lsh.py
# More teaching data for video 7: IVF (k-means clusters) and LSH (random hyperplanes) on our 83 real vectors,
# plus scalar quantization of one real vector. Our own small code, same ideas as the real indexes.
import json, numpy as np, lancedb, sys
sys.path.insert(0, '.')
from index import embed
d = json.load(open('demo.json'))
rows = lancedb.connect('vectordb').open_table('chunks').to_arrow().to_pylist()
U = np.array([r['vector'] for r in rows], float); U /= np.linalg.norm(U, axis=1, keepdims=True)
C0 = U - U.mean(0); _, _, Vt = np.linalg.svd(C0, full_matrices=False); P = C0 @ Vt[:2].T; lo, hi = P.min(0), P.max(0)
proj = lambda X: ((X - U.mean(0)) @ Vt[:2].T - lo) / (hi - lo)
q = np.array(embed(["Is there a fee to post them back?"])[0], float); q /= np.linalg.norm(q)
exact = list(np.argsort(-(U @ q))[:5])
# IVF: k-means with 6 groups (cosine), search the 1 and 2 closest groups
rng = np.random.default_rng(7); K = 6; cen = U[rng.choice(len(U), K, replace=False)]
for _ in range(25):
    lab = np.argmax(U @ cen.T, 1)
    cen = np.array([U[lab == k].mean(0) if (lab == k).any() else cen[k] for k in range(K)]); cen /= np.linalg.norm(cen, axis=1, keepdims=True)
lab = np.argmax(U @ cen.T, 1); order = list(np.argsort(-(cen @ q)))
ivf = {'K': K, 'label': lab.tolist(), 'centroids2d': proj(cen).round(4).tolist(), 'groupsByCloseness': [int(x) for x in order], 'sizes': np.bincount(lab, minlength=K).tolist()}
for probe in (1, 2):
    cand = [i for i in range(len(U)) if lab[i] in order[:probe]]
    top = sorted(cand, key=lambda i: -(U[i] @ q))[:5]
    ivf[f'probe{probe}'] = {'checked': len(cand) + K, 'top5': [int(i) for i in top], 'found_of_exact5': int(len(set(top) & set(exact)))}
# LSH: 4 random hyperplanes -> 16 buckets; search only the question's bucket
H = rng.standard_normal((4, U.shape[1])); code = lambda X: ((X @ H.T) > 0).astype(int) @ (1 << np.arange(4))
b = code(U); bq = int(code(q[None])[0]); cand = [i for i in range(len(U)) if b[i] == bq]
top = sorted(cand, key=lambda i: -(U[i] @ q))[:5]
lsh = {'planes': 4, 'bucket': b.tolist(), 'qbucket': bq, 'checked': len(cand), 'top5': [int(i) for i in top], 'found_of_exact5': int(len(set(top) & set(exact))),
       'buckets_used': int(len(set(b.tolist())))}
# scalar quantization of the real 'Returning shoes' row: float32 -> 8-bit integers (0..255) over the vector's range
v = np.array(d['row']['vector'], float); mn, mx = v.min(), v.max(); s8 = np.round((v - mn) / (mx - mn) * 255).astype(int); back = s8 / 255 * (mx - mn) + mn
sq = {'first8': v[:8].round(4).tolist(), 'codes8': s8[:8].tolist(), 'back8': back[:8].round(4).tolist(), 'min': round(mn, 4), 'max': round(mx, 4),
      'bytes_float32': int(v.size * 4), 'bytes_sq8': int(v.size), 'max_error': round(float(np.abs(back - v).max()), 4)}
d.update({'exact5_fee': [int(i) for i in exact], 'ivf': ivf, 'lsh': lsh, 'sq': sq, 'q2d': proj(q[None])[0].round(4).tolist()})
json.dump(d, open('demo.json', 'w'), ensure_ascii=False)
print('IVF sizes', ivf['sizes'], 'probe1', ivf['probe1'], 'probe2', ivf['probe2']); print('LSH', {k: v for k, v in lsh.items() if k != 'bucket'}); print('SQ', sq)
