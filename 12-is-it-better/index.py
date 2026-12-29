"""Build the search index: cut every document in docs/ into chunks, embed each chunk once,
and save chunks, vectors and metadata in a LanceDB table (a folder on disk, see DB_PATH),
with a keyword index on the text as well.
Run it after ingest.py, and again whenever docs/ changes:  python index.py
"""
import json
import os
import pathlib
import time
import urllib.request

import lancedb
from lancedb.index import FTS, HnswFlat

HERE = pathlib.Path(__file__).parent
DB_PATH = HERE / "vectordb"      # the database: a folder of files, no server needed
TABLE = "chunks"                 # the table that holds one row per chunk
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "80"))      # the most words in one chunk
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "20"))  # words repeated from the end of the chunk before
EMBED_BASE_URL = os.environ.get("EMBED_BASE_URL", os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1")).rstrip("/")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
EMBED_API_KEY = os.environ.get("EMBED_API_KEY", os.environ.get("LLM_API_KEY", ""))
INDEX_MIN_ROWS = 5000   # below this, searching every row is already fast; an index needs rows to learn from


def load(path):
    """A document from docs/: its metadata above the --- line, its text below."""
    meta, _, text = path.read_text(encoding="utf-8").partition("\n---\n")
    info = dict(line.split(": ", 1) for line in meta.splitlines() if ": " in line)
    return info, info["title"] + "\n" + text.strip()


def chunk(source, text):
    """Cut one document into chunks: first at its headings (## lines), then any part longer than
    CHUNK_SIZE words into pieces of CHUNK_SIZE words, each starting CHUNK_OVERLAP words before the last one ended.
    Every chunk starts with the document's title and its heading, so it still makes sense on its own."""
    title, _, body = text.partition("\n")
    parts, heading, lines = [], "", []
    for line in body.splitlines() + ["## "]:   # the empty heading at the end closes the last part
        if line.startswith("## "):
            if lines:
                parts.append((heading, " ".join(lines).split()))   # the part's words, in order
            heading, lines = line[3:], []
        else:
            lines.append(line)
    chunks = []
    for heading, part_words in parts:
        step = CHUNK_SIZE - CHUNK_OVERLAP
        starts = range(0, max(len(part_words) - CHUNK_OVERLAP, 1), step) if len(part_words) > CHUNK_SIZE else [0]
        for n, start in enumerate(starts, 1):
            name = source + (" · " + heading if heading else "") + (f" · part {n}" if len(starts) > 1 else "")
            label = title + (" · " + heading if heading else "")
            chunks.append((name, label + "\n" + " ".join(part_words[start:start + CHUNK_SIZE])))
    return chunks


def embed(texts):
    """Embeddings: the embedding model turns each text into a vector, a list of numbers that stands for its meaning.
    Texts go in batches of 64, because some services refuse very large requests."""
    headers = {"Content-Type": "application/json"}
    if EMBED_API_KEY:
        headers["Authorization"] = "Bearer " + EMBED_API_KEY
    vectors = []
    for start in range(0, len(texts), 64):
        body = json.dumps({"model": EMBED_MODEL, "input": texts[start:start + 64]}).encode()
        request = urllib.request.Request(EMBED_BASE_URL + "/embeddings", body, headers)
        with urllib.request.urlopen(request, timeout=300) as reply:
            vectors += [item["embedding"] for item in json.load(reply)["data"]]
    return vectors


def build():
    rows = []
    for path in sorted((HERE / "docs").glob("*.md")):
        info, text = load(path)
        for name, chunk_text in chunk(info["source"], text):
            # one row: the chunk's name, its text, and metadata we can filter on later
            rows.append({"chunk": name, "text": chunk_text, "source": info["source"], "title": info["title"],
                         "type": info["type"], "updated": info["updated"]})
    start = time.time()
    for row, vector in zip(rows, embed([row["text"] for row in rows])):
        row["vector"] = vector
    print(f"Embedded {len(rows)} chunks with {EMBED_MODEL} in {time.time() - start:.1f} s")
    db = lancedb.connect(DB_PATH)
    table = db.create_table(TABLE, rows, mode="overwrite")   # overwrite: the table always matches docs/
    if len(rows) >= INDEX_MIN_ROWS:
        # HNSW on the full vectors, in one group (num_partitions=1): no compression, no splitting
        table.create_index("vector", config=HnswFlat(distance_type="cosine", num_partitions=1))
        print("Built an HNSW index")
    else:
        print(f"{len(rows)} rows: small enough to search every row, no index needed")
    # A keyword index on the text column: finds exact words (KL-4071 is split into kl and 4071), scored with BM25
    table.create_index("text", config=FTS())
    print("Built a keyword (full-text) index on the text column")
    print(f"Saved table '{TABLE}' in {DB_PATH.name}/ with {table.count_rows()} rows")


if __name__ == "__main__":
    build()
