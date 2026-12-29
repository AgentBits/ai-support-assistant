# 7. Search it fast

## The problem

Video 6 searched by meaning, but in plain Python, and it embedded every chunk again each time the app started. At 50,000 chunks that took 3.17 s for every question, and about 8 minutes of embedding at every restart (calculated). The shop wants to add its product list now, and its order history later: tens of thousands of chunks.

## The fix

A **vector database**. It does two jobs:

1. **It keeps things.** Each chunk is a row in a table: its text, its vector, and metadata (source, title, type, date), saved on disk. Nothing is embedded again when the app starts.
2. **It searches fast.** It compares vectors in compiled code, not a Python loop. For big tables it builds an **index**, a structure that lets a search skip most rows. Finding close vectors without checking every one is **approximate nearest neighbour search (ANN)**. The most common ANN index is **HNSW** ([Malkov and Yashunin, 2016](https://arxiv.org/abs/1603.09320)): layers of links between vectors, searched from a sparse top layer down. It can occasionally miss the very closest vector.

It can also apply a **metadata filter**, for example search only `type = 'PDF'`.

### How a vector database finds things

The video draws each method on our own 83 vectors. Two scripts in this folder make those drawings' data from your own table, so you can see the same numbers (run them after `index.py`; they need Ollama for the question's vector):

```
python demo_hnsw.py      # a small HNSW of our own (about 40 lines), exact vs HNSW search paths
python demo_ivf_lsh.py   # IVF (6 clusters), LSH (4 random cuts), 8-bit scalar quantization
```

They write `demo.json`. They are our own small versions of each idea, not LanceDB's code.

| Method | How it skips work | What it trades | On our 83 vectors |
|---|---|---|---|
| Exact (flat) | It doesn't: compares every row | Always right; time grows with every row | 83 of 83 checked |
| IVF | Sorts vectors into clusters; checks only the closest clusters | More clusters checked = fewer misses, slower | 1 cluster: 19 checked, missed "How to start a return"; 2 clusters: 44, found it first |
| HNSW | Layers of links; starts at the top and walks towards the question | Fast; keeps every link in memory; can miss one | 30 of 83 checked; found the answer first; missed the 4th of the exact top 5 |
| LSH | Random cuts make buckets; checks only the question's bucket | Very fast; needs many sets of cuts to avoid empty buckets | 4 cuts: the question's bucket was empty |
| Quantization (SQ, PQ) | Doesn't skip rows: makes each vector smaller | Less memory and faster comparisons; a little less exact | SQ, 8-bit: 3,072 → 768 bytes, biggest change 0.0006 |

LanceDB 0.42.1 offers these index types: `IvfFlat`, `IvfSq`, `IvfPq`, `IvfRq`, `HnswFlat`, `HnswSq`, `HnswPq`, `IvfHnswFlat`, `IvfHnswSq`, `IvfHnswPq`. `index.py` uses `HnswFlat` from 5,000 rows up.

### Which vector database (pages opened 27 December 2026)

**Ranking.** [DB-Engines, vector DBMS, December 2026](https://db-engines.com/en/ranking/vector+dbms) (opened and checked 27 December 2026):

1. Elasticsearch
2. OpenSearch
3. Couchbase
4. Pinecone
5. Milvus
6. Kdb
7. Qdrant
8. Weaviate
9. DolphinDB
10. MarkLogic
11. …
12. Chroma

The top three are general databases with vector search added. Pinecone, Milvus, Qdrant and Weaviate are the top ones built only for vectors.

**Open source, run it yourself:**

| Name | Licence | Latest (date) | Runs inside Python with only `pip`? | Stores in | Default search |
|---|---|---|---|---|---|
| [LanceDB](https://github.com/lancedb/lancedb) (picked) | Apache-2.0 | 0.42.1 (2026-11-30) | Yes | tables | every row, until you build an index |
| [Chroma](https://github.com/chroma-core/chroma) | Apache-2.0 | 1.5.9 (2026-05-05) | Yes | collections | HNSW |
| [Qdrant](https://github.com/qdrant/qdrant) | Apache-2.0 | 1.21.0 (2026-12-21) | Local mode, for development only | collections | HNSW |
| [Milvus](https://github.com/milvus-io/milvus) | Apache-2.0 | 3.0.8 (2026-12-16) | Through [Milvus Lite](https://milvus.io/docs/milvus_lite.md) | collections | several |
| [Weaviate](https://github.com/weaviate/weaviate) | BSD-3-Clause | 1.41.3 (2026-12-10) | Embedded mode is experimental | collections | HNSW |
| [pgvector](https://github.com/pgvector/pgvector) | PostgreSQL | 1.0.0 (2026-12-08) | No, needs a Postgres server | tables | exact; HNSW or IVFFlat optional |
| [FAISS](https://github.com/facebookresearch/faiss) | MIT | 1.16.1 (2026-12-04) | Yes, but it's a library, not a database | indexes | you choose |

**Managed, they run it for you:**

| Service | What it is | Free tier (only where the official page says so) |
|---|---|---|
| [Pinecone](https://www.pinecone.io/pricing/) | serverless vector database | Starter plan |
| [Zilliz Cloud](https://zilliz.com/pricing) | managed Milvus | Free plan |
| [Qdrant Cloud](https://qdrant.tech/pricing/) | managed Qdrant | Free forever (one small node) |
| [Weaviate Cloud](https://weaviate.io/pricing) | managed Weaviate | Free forever (limits on the page) |
| [MongoDB Atlas Vector Search](https://www.mongodb.com/docs/atlas/atlas-vector-search/vector-search-overview/) | vector search inside MongoDB | not confirmed |
| [Elastic Cloud](https://www.elastic.co/pricing) | managed Elasticsearch | trial |
| AWS | [OpenSearch Service](https://aws.amazon.com/opensearch-service/pricing/), [S3 Vectors](https://aws.amazon.com/s3/features/vectors/), Aurora PostgreSQL with pgvector | not stated |
| Google | [Vertex AI Vector Search](https://docs.cloud.google.com/vertex-ai/docs/vector-search/overview), AlloyDB | not stated |
| Azure | [AI Search](https://learn.microsoft.com/en-us/azure/search/vector-search-overview) (free tier), [Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/vector-search) | AI Search: yes |

Services change: **Chroma Cloud shut down on 22 December 2026** ([notice](https://www.trychroma.com/pricing)); open-source Chroma carries on. Check prices and limits on the official pages before you choose.

**Why LanceDB here:** open source, runs inside Python with one `pip install` (no server, no Docker), uses tables, filters with simple SQL, and installed cleanly on the newest Python we use (3.15). On that Python, `pip install chromadb` installed version 0.3.23, which failed on import; on Python 3.12 the current Chroma 1.5.9 installed fine, so Chroma is a good choice if your Python is 3.12 or 3.13.

**Outcome.** All 16 test questions got exactly the same answers as video 6. The database changes the speed, not the results: at 83 rows it still checks every row. For example:

> **Is there a fee to post them back?** Within one working day, we send a free return label.

The app now starts by opening the table (`Opened table 'chunks' with 83 chunks`), with no embedding.

**Speed at 50,000 rows** (`python scale_test.py`, on our laptop; the rows are copies of our 83 real vectors with a little random noise; the index is HNSW on the full vectors in one group, `HnswFlat(num_partitions=1)`):

```
Plain Python, 50,000 rows: 4.01 s per question
Database, no index: 17.4 ms per question
Built an HNSW index in 4.3 s
Database, HNSW index: 5.4 ms per question
The index found 25 of the 25 exact top-5 rows (approximate search)
```

Most of the gain is fast compiled code; at this size the HNSW index adds about 3× more, and it matters most for much bigger tables. Finding 25 of 25 is an easy test (copies of only 83 chunks); on real data HNSW can miss the very closest vector now and then. Video 6 measured 3.17 s for the Python loop with slightly different test rows. LanceDB's default HNSW indexes (`HnswSq`, `HnswPq`) also sort the vectors into clusters and compress them, which is faster for very large tables and a little less exact.

**What still goes wrong.** We added the shop's product list (`source/site/our-shoes.html`, 20 shoes with codes like KL-4071). Meaning search is bad at exact codes:

- **Is the KL-4071 waterproof?** → "I don't know. Please contact the shop to ask." The chunk with its row was in the prompt (4th of 5), next to rows for look-alike codes KL-4017, KL-4710 and KL-4107, which aren't waterproof. The model didn't pick the right row out.
- **How much is the BK-2230?** → "I don't know. Please contact the shop to ask." The chunk with BK-2230 wasn't retrieved at all.
- **Is the Trail Runner waterproof?** → "I don't know. Please contact the shop to ask." The chunk with the Trail Runner wasn't retrieved either.

In a long table, rows blur together for an embedding model, codes and names alike. Video 8 brings keyword search back and combines it with meaning.

## What changed in this folder

- `index.py` (new): cuts `docs/` into chunks, embeds them once and saves them in the LanceDB table `chunks` in `vectordb/`. `chunk()`, `embed()` and the `CHUNK_` and `EMBED_` settings moved here from `app.py`. It builds an HNSW index (`HnswFlat`, one group, no compression) at 5,000 rows or more.
- `app.py`: opens the table at start; `retrieve()` is one database search. `similarity()`, `VECTORS` and the start-up embedding are gone.
- `search.py` (new): searches the table without the chat model, with an optional `--where` filter.
- `scale_test.py` (new): the 50,000-row speed test.
- `source/site/our-shoes.html` (new): the shop's product list (made up, like the rest of the shop).
- `requirements.txt`: adds `lancedb==0.42.1`. `.gitignore`: adds `vectordb/`.
- `demo_hnsw.py`, `demo_ivf_lsh.py`: our own small versions of HNSW, IVF, LSH and quantization on the 83 vectors, for the drawings in the video (not used by the app).

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With 4–8 GB, use the smaller model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. A 4 GB Linux test box ran the 3B model without running out of memory, but left little room for anything else |
| **Free disk space** | About 3 GB on macOS · about 6 GB on Windows · Linux: model plus Ollama | The model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). We didn't measure a native Linux install |
| **Software** | [Ollama](https://ollama.com) and Python 3.10 or newer | Two Python packages, `pypdf` and `lancedb` (both open source), in a virtual environment: about 390 MB. Plus the embedding model `nomic-embed-text`: 274 MB |
| **Internet** | Only for the downloads | After that, everything runs on your computer |

Measured on a Mac and in a small Linux container (2 CPUs, 4 GB). **Windows has not been tested by us yet**; its numbers come from Ollama's documentation.

**`ingest.py` has been tested on macOS only so far** (Python 3.15, pypdf 7.4.2). It uses nothing specific to one system.

**How fast to expect:** after the first question, a reply took about 0.4 s on an Apple M1 Pro laptop, and 5–15 s on the small 2-CPU Linux box (with the thread fix in Troubleshooting). The first question after starting is slower, because the model is loading: about 1.5 s on the Mac, about 26 s on the Linux box.

### Install

**macOS**

1. Download Ollama from [ollama.com](https://ollama.com), open `ollama.dmg` and drag Ollama to Applications. Open it once; it runs in the menu bar.
2. Check Python: open Terminal and type `python3 --version`. You need 3.10 or newer. If it's older or missing, install Python from [python.org](https://www.python.org/downloads/).

**Windows**

1. Download and run `OllamaSetup.exe` from [ollama.com](https://ollama.com). It doesn't need administrator rights and runs in the background.
2. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/). On the first screen, tick **Add python.exe to PATH**.
3. Use PowerShell for the commands below.

**Linux**

1. Install Ollama: `curl -fsSL https://ollama.com/install.sh | sh`
2. If Ollama isn't running, start it: `sudo systemctl start ollama` (or run `ollama serve` in its own terminal).
3. Check Python with `python3 --version` (3.10 or newer). On Debian and Ubuntu, virtual environments need one more package: `sudo apt install python3-venv`.

### Get the code and the model

```
git clone https://github.com/AgentBits/ai-support-assistant
cd ai-support-assistant/07-search-it-fast
ollama pull llama3.2
ollama pull nomic-embed-text
```

### Make a virtual environment and install the packages

A virtual environment keeps this folder's package apart from the rest of your computer. You make it once.

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `python3 -m venv .venv` | `python -m venv .venv` |
| `source .venv/bin/activate` | `.venv\Scripts\activate` |
| `pip install -r requirements.txt` | `pip install -r requirements.txt` |

The prompt now starts with `(.venv)`. In a new terminal, run the `activate` line again. To leave it, type `deactivate`.

### Settings

Set none of them and the defaults are used.

| Setting | Default | Change it when |
|---|---|---|
| `CHUNK_SIZE` | `80` | You want bigger or smaller chunks (words). On our questions, 40 and 150 scored lower |
| `CHUNK_OVERLAP` | `20` | You want more or fewer words repeated between chunks. Must be smaller than `CHUNK_SIZE` |
| `TOP_CHUNKS` | `5` | You want more or fewer chunks in the prompt. More chunks = a bigger prompt |
| `EMBED_MODEL` | `nomic-embed-text` | You want another embedding model: `all-minilm` (smaller; scored lower on our questions), or one your provider offers. Run `ollama pull <name>` first for Ollama |
| `EMBED_BASE_URL` | same as `LLM_BASE_URL` | The embedding model runs on a different service from the chat model (note the `/v1`) |
| `EMBED_API_KEY` | same as `LLM_API_KEY` | Only for an embedding provider that needs a key |
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | The model runs somewhere else: another computer's Ollama or a provider's address (note the `/v1`) |
| `LLM_MODEL` | `llama3.2` | Replies are slow or memory is short: `llama3.2:1b`, or another model your service offers |
| `LLM_API_KEY` | empty | Only for a provider that needs a key (video 11). Ollama doesn't |
| `PORT` | `8200` | Something else is using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2) |

How to set one:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `EMBED_MODEL=all-minilm python app.py` | `$env:EMBED_MODEL="all-minilm"; python app.py` |

### Build and run

```
python ingest.py
python index.py
python app.py
```

`index.py` prints `Embedded 83 chunks…`, `83 rows: small enough to search every row, no index needed` and `Saved table 'chunks' in vectordb/ with 83 rows`. On the first run LanceDB also prints a `WARN … No existing dataset … it will be created` line: that is normal.

Run `python index.py` again whenever `docs/` changes, or after changing `EMBED_MODEL`, `CHUNK_SIZE` or `CHUNK_OVERLAP`.

### Look inside and troubleshoot

```
$ python search.py "Can I return it?"
1. 0.63  source/site/returns-and-refunds.html · Returning shoes  (web page, updated 2026-03-01)
2. 0.62  source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1  (PDF, updated 2026-03-01)
3. 0.61  source/site/returns-and-refunds.html · How to start a return  (web page, updated 2026-03-01)
4. 0.61  source/pdf/terms-of-sale.pdf · 2. Orders · part 2  (PDF, updated 2026-03-01)
5. 0.60  source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 2  (PDF, updated 2026-03-01)
$ python search.py "Can I return it?" --where "type = 'PDF'"
1. 0.62  source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1  (PDF, updated 2026-03-01)
2. 0.61  source/pdf/terms-of-sale.pdf · 2. Orders · part 2  (PDF, updated 2026-03-01)
3. 0.60  source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 2  (PDF, updated 2026-03-01)
4. 0.55  source/pdf/terms-of-sale.pdf · 2. Orders · part 1  (PDF, updated 2026-03-01)
5. 0.55  source/pdf/terms-of-sale.pdf · 6. Faulty shoes  (PDF, updated 2026-03-01)
$ ls vectordb
chunks.lance
$ python -c "import lancedb; t = lancedb.connect('vectordb').open_table('chunks'); print(t.count_rows()); print(t.schema)"
83
chunk: string
text: string
source: string
title: string
type: string
updated: string
vector: fixed_size_list<item: float>[768]
  child 0, item: float
```

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `ValueError: Table 'chunks' was not found` | `index.py` hasn't run (or ran in another folder) | `python index.py`, then start the app |
| `query dim(384) doesn't match the column vector vector dim(768)` | The table was built with another embedding model | Run `python index.py` again with the same `EMBED_MODEL` as the app |
| `WARN … No existing dataset … it will be created` | First run, the table didn't exist yet | Normal |
| `ModuleNotFoundError: No module named 'lancedb'` | The virtual environment isn't active | Activate it, then `pip install -r requirements.txt` |
| An answer looks wrong | Wrong chunks were found | `python search.py "your question"` shows which chunks come back, and their scores |
| The app answers from old text | `docs/` changed but the table didn't | `python ingest.py`, then `python index.py` |
| Everything from video 6 (embedding model, Ollama) | | See [video 6's troubleshooting](../06-find-by-meaning/README.md#troubleshooting) |

## New words

Vector database, index, exact search, approximate nearest neighbour search (ANN), HNSW, IVF, LSH, quantization, metadata filter. See [Glossary.md](Glossary.md).

Next: words still matter.
