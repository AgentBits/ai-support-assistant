"""Keep the search index in step with docs/: cut every document into chunks, embed each chunk,
and save chunks, vectors and metadata in a LanceDB table (a folder on disk, see DB_PATH),
with a keyword index on the text as well.

Video 13: an incremental update. Every row keeps a fingerprint of its text (sha256). When docs/ changes,
only chunks whose text is new or different are embedded again; chunks that are gone are deleted; the rest stay.
Each update is a new numbered version of the index (history in vectordb/history.json); you can go back to one.
A full re-index (every chunk embedded again) happens only when it must: no table yet, or the embedding model
or the chunk settings changed, because then every vector or every chunk is different.
Video 14: every row also has an audience column (who may see it, from docs/), which the app filters on.
Video 15: and an owner column ("shop", or "community" for pages posted by others), for the app's TRUST setting.

Run it after ingest.py:   python index.py            update: embed only what changed
                          python index.py --full     re-index everything
                          python index.py --versions list the index versions
                          python index.py --restore 3   go back to index version 3
"""
import hashlib
import json
import os
import sys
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
# Video 18: some embedding models want a few words in front of each text, one form for the pages and one for questions
# (read the model's card). Empty by default, so earlier videos are unchanged. EmbeddingGemma 2 (Sarvam):
#   EMBED_DOC_PREFIX="title: none | text: "   EMBED_QUERY_PREFIX="task: search result | query: "
EMBED_DOC_PREFIX = os.environ.get("EMBED_DOC_PREFIX", "")
EMBED_QUERY_PREFIX = os.environ.get("EMBED_QUERY_PREFIX", "")
INDEX_MIN_ROWS = 5000   # below this, searching every row is already fast; an index needs rows to learn from
HISTORY = DB_PATH / "history.json"   # one entry per index version: what changed, how long it took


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


def embed(texts, query=False):
    """Embeddings: the embedding model turns each text into a vector, a list of numbers that stands for its meaning.
    Texts go in batches of 64, because some services refuse very large requests.
    Video 18: query=True for a question, False for a page; each gets its prefix, if one is set."""
    prefix = EMBED_QUERY_PREFIX if query else EMBED_DOC_PREFIX
    texts = [prefix + t for t in texts] if prefix else texts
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


def sha(text):
    """A fingerprint of a chunk's text: the same text always gives the same 64 characters, any change gives others."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def settings():
    s = {"embed_model": EMBED_MODEL, "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP}
    if EMBED_DOC_PREFIX:   # video 18: only when set, so an index built without one still matches; a new prefix rebuilds it
        s["embed_doc_prefix"] = EMBED_DOC_PREFIX
    return s


def current_rows():
    """Every chunk docs/ gives today, with its metadata and fingerprint (no vectors yet)."""
    rows = []
    for path in sorted((HERE / "docs").glob("*.md")):
        info, text = load(path)
        for name, chunk_text in chunk(info["source"], text):
            # one row: the chunk's name, its text, and metadata we can filter on later
            rows.append({"chunk": name, "text": chunk_text, "source": info["source"], "title": info["title"],
                         "type": info["type"], "updated": info["updated"], "audience": info.get("audience", "everyone"), "owner": info.get("owner", "shop"),
                         "sha": sha(chunk_text)})
    return rows


def history():
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def save_history(entry):
    entries = history() + [entry]
    HISTORY.write_text(json.dumps(entries, indent=1))
    return entry["index_version"]


def keyword_index(table):
    # A keyword index on the text column: finds exact words (KL-4071 is split into kl and 4071), scored with BM25.
    # Rebuilt after every change, so new and changed chunks can be found by their words too.
    table.create_index("text", config=FTS(), replace=True)


def build(reason="--full"):
    """Re-index: embed every chunk again and write a new table."""
    start = time.time()
    rows = current_rows()
    for row, vector in zip(rows, embed([row["text"] for row in rows])):
        row["vector"] = vector
    embed_s = time.time() - start
    print(f"Embedded {len(rows)} chunks with {EMBED_MODEL} in {embed_s:.2f} s")
    table = lancedb.connect(DB_PATH).create_table(TABLE, rows, mode="overwrite")   # overwrite: the table matches docs/
    if len(rows) >= INDEX_MIN_ROWS:
        # HNSW on the full vectors, in one group (num_partitions=1): no compression, no splitting
        table.create_index("vector", config=HnswFlat(distance_type="cosine", num_partitions=1))
        print("Built an HNSW index")
    keyword_index(table)
    version = save_history({"index_version": len(history()) + 1, "kind": "full re-index", "reason": reason,
                            "when": time.strftime("%Y-%m-%d %H:%M:%S"), **settings(), "rows": len(rows),
                            "added": len(rows), "changed": 0, "deleted": 0, "metadata_only": 0, "unchanged": 0,
                            "embedded": len(rows), "reused": 0, "pages_changed": sorted({r["source"] for r in rows}),
                            "embed_seconds": round(embed_s, 2), "seconds": round(time.time() - start, 2), "lance_version": table.version})
    print(f"Saved table '{TABLE}' in {DB_PATH.name}/ with {table.count_rows()} rows · index version {version}")


def update():
    """Incremental update: compare today's chunks with the table's by name and fingerprint.
    added: a name the table doesn't have · changed: same name, other text · deleted: a name docs/ no longer gives ·
    metadata only: same text, other metadata (the updated date, or who may see it). Only added and changed chunks are embedded,
    and not even those when the same text is already in the table under another name (its vector is reused)."""
    db = lancedb.connect(DB_PATH)
    last = history()[-1] if history() else None
    try:
        table = db.open_table(TABLE)
    except Exception:   # no table yet
        table = None
    if table is None or not last:
        return build("no index yet")
    if {k: last.get(k) for k in settings()} != settings():
        return build(f"settings changed: {last.get('embed_model')}, {last.get('chunk_size')}/{last.get('chunk_overlap')} -> "
                     f"{EMBED_MODEL}, {CHUNK_SIZE}/{CHUNK_OVERLAP}")
    start = time.time()
    if "sha" not in table.schema.names:
        return build("table has no fingerprints yet (built before video 13)")
    if "audience" not in table.schema.names:
        return build("table has no audience column yet (built before video 14)")
    if "owner" not in table.schema.names:
        return build("table has no owner column yet (built before video 15's trusted sources)")
    old = {r["chunk"]: r for r in table.to_arrow().select(["chunk", "sha", "updated", "audience", "owner", "source", "vector"]).to_pylist()}
    new = {r["chunk"]: r for r in current_rows()}
    added = [n for n in new if n not in old]
    deleted = [n for n in old if n not in new]
    changed = [n for n in new if n in old and new[n]["sha"] != old[n]["sha"]]
    meta = [n for n in new if n in old and new[n]["sha"] == old[n]["sha"]
            and (new[n]["updated"], new[n]["audience"], new[n]["owner"]) != (old[n]["updated"], old[n]["audience"], old[n]["owner"])]
    unchanged = len(new) - len(added) - len(changed) - len(meta)
    by_sha = {r["sha"]: r["vector"] for r in old.values()}            # text the table already has a vector for
    todo = [new[n] for n in added + changed]
    need = [r for r in todo if r["sha"] not in by_sha]
    embed_start = time.time()
    vectors = dict(zip([r["sha"] for r in need], embed([r["text"] for r in need]))) if need else {}
    embed_s = time.time() - embed_start
    for r in todo:
        r["vector"] = vectors.get(r["sha"]) or by_sha[r["sha"]]
    quote = lambda names: ", ".join("'" + n.replace("'", "''") + "'" for n in names)
    if deleted or changed:
        table.delete(f"chunk IN ({quote(deleted + changed)})")       # a changed chunk: its old row out, its new row in
    if todo:
        table.add(todo)
    for n in meta:
        table.update(where=f"chunk = {quote([n])[0:]}", values={"updated": new[n]["updated"], "audience": new[n]["audience"], "owner": new[n]["owner"]})
    if todo or deleted or meta:
        keyword_index(table)
    pages = sorted({(new.get(n) or old[n])["source"] for n in added + changed + deleted + meta})
    entry = {"index_version": len(history()) + 1, "kind": "incremental update", "reason": "docs/ changed" if pages else "nothing changed",
             "when": time.strftime("%Y-%m-%d %H:%M:%S"), **settings(), "rows": table.count_rows(),
             "added": len(added), "changed": len(changed), "deleted": len(deleted), "metadata_only": len(meta), "unchanged": unchanged,
             "embedded": len(need), "reused": len(todo) - len(need), "pages_changed": pages,
             "chunks": {"added": added, "changed": changed, "deleted": deleted, "metadata_only": meta},
             "embed_seconds": round(embed_s, 2), "seconds": round(time.time() - start, 2), "lance_version": table.version}
    version = save_history(entry)
    print(f"Index version {version}: {len(added)} added, {len(changed)} changed, {len(deleted)} deleted, {len(meta)} metadata only, "
          f"{unchanged} unchanged · embedded {len(need)} (reused {len(todo) - len(need)}) in {embed_s:.2f} s · {entry['seconds']:.2f} s in all")
    for p in pages:
        print("  changed page:", p)
    print(f"Table '{TABLE}': {entry['rows']} rows")


def versions():
    for h in history():
        print(f"v{h['index_version']}  {h['when']}  {h['kind']:<19} {h['rows']:>4} rows · +{h['added']} ~{h['changed']} -{h['deleted']}"
              f" · embedded {h['embedded']} · {h['seconds']} s · {h['reason']}")


def restore(n):
    """Go back to index version n: LanceDB keeps every version of the table, so this is a new version with n's rows."""
    h = {e["index_version"]: e for e in history()}[n]
    table = lancedb.connect(DB_PATH).open_table(TABLE)
    table.restore(h["lance_version"])
    keyword_index(table)
    version = save_history({**{k: h[k] for k in settings()}, "index_version": len(history()) + 1, "kind": "restore", "reason": f"back to v{n}",
                            "when": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": table.count_rows(), "added": 0, "changed": 0, "deleted": 0,
                            "metadata_only": 0, "unchanged": table.count_rows(), "embedded": 0, "reused": 0, "pages_changed": [],
                            "embed_seconds": 0, "seconds": 0, "lance_version": table.version})
    print(f"Index version {version}: the rows of v{n} ({table.count_rows()} rows). Run python index.py to catch up with docs/ again.")


if __name__ == "__main__":
    if "--full" in sys.argv:
        build()
    elif "--versions" in sys.argv:
        versions()
    elif "--restore" in sys.argv:
        restore(int(sys.argv[sys.argv.index("--restore") + 1]))
    else:
        update()
