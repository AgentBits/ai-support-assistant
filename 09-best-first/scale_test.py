"""How fast is search at 50,000 chunks? We don't have 50,000 real chunks, so this copies our real chunk
vectors (with a little random noise) into a separate table, scale_test, and times three ways to search it:
plain Python (video 6's way), the database without an index, and the database with an HNSW index.
    python scale_test.py        (needs index.py to have run first)
"""
import math
import random
import statistics
import time

import lancedb
from lancedb.index import HnswFlat

from index import DB_PATH, TABLE, embed

ROWS = 50_000
QUESTIONS = ["Is there a fee to post them back?", "How long does delivery take?", "Can I return a gift card?",
             "Which payment methods do you take?", "Where is my parcel?"]


def similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def timed(search):
    start = time.perf_counter()
    result = search()
    return time.perf_counter() - start, result


db = lancedb.connect(DB_PATH)
real = db.open_table(TABLE).to_arrow().to_pylist()
random.seed(1)
rows = [{"id": i, "chunk": real[i % len(real)]["chunk"],
         "vector": [x + random.gauss(0, 0.01) for x in real[i % len(real)]["vector"]]} for i in range(ROWS)]
table = db.create_table("scale_test", rows, mode="overwrite")
asked = embed(QUESTIONS)

python_s = statistics.median(timed(lambda: sorted(((similarity(q, r["vector"]), r["id"]) for r in rows), reverse=True)[:5])[0]
                             for q in asked[:3])
print(f"Plain Python, {ROWS:,} rows: {python_s:.2f} s per question")

exact = [timed(lambda q=q: [r["id"] for r in table.search(q).distance_type("cosine").limit(5).to_list()]) for q in asked]
print(f"Database, no index: {statistics.median(t for t, _ in exact) * 1000:.1f} ms per question")

start = time.time()
# HNSW on the full vectors, in one group (num_partitions=1): no compression, no splitting
table.create_index("vector", config=HnswFlat(distance_type="cosine", num_partitions=1))
print(f"Built an HNSW index in {time.time() - start:.1f} s")

fast = [timed(lambda q=q: [r["id"] for r in table.search(q).distance_type("cosine").limit(5).to_list()]) for q in asked]
print(f"Database, HNSW index: {statistics.median(t for t, _ in fast) * 1000:.1f} ms per question")
same = sum(len(set(a) & set(b)) for (_, a), (_, b) in zip(exact, fast))
print(f"The index found {same} of the {5 * len(asked)} exact top-5 rows (approximate search)")
db.drop_table("scale_test")
