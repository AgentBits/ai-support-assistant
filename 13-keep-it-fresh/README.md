# 13. Keep it fresh

## The problem

Video 12's test found it: the shop changed its student discount page (10% → 15%, code STUDENT10 → STUDENT15), and our assistant still gave the old code. The page was right; the index was out of date. We had built the index once, from the pages as they were, and search only reads the index, never the website.

On that out-of-date index, Claude Haiku 5.5 (through the app, citations on) answered:

| Question | Reply on the out-of-date index | Why |
|---|---|---|
| What's the student discount code? | *"The student discount code is 'STUDENT10' …"* | the index still holds the old page text |
| Do you price match? | *"Yes, if you find an identical item cheaper …"* | the page was deleted, but its chunks were still in the index |
| Do you offer gift wrapping? | *"I don't know. Please contact the shop to ask."* | the page is new; the index had never seen it |
| (after an earlier reply gave 15%) How do I get it? | *"Correction: the discount is 10%, not 15% …"* | it "corrected" the right answer back to the old one |

This week's change in our made-up shop (Blue Kite Shoes is made up): `student-discount.html` changed, `price-matching.html` deleted, `gift-wrapping.html` added.

## The fix: an ingestion pipeline that notices changes, and an incremental update

**The ingestion pipeline** is the path from the shop's page to our index: `source/` → `ingest.py` → `docs/` → `index.py` → `vectordb/`. Each step reads what the step before it wrote, so when a page changes, the steps after it run again.

- `ingest.py` now says what happened to each page (new, changed, same) and removes a page from `docs/` when its source is gone. It ends with a summary line, e.g. `1 new · 1 changed · 1 removed · 30 same`.

**Re-indexing** (`python index.py --full`) throws the old index away and builds it again from every page. It's needed when the embedding model or the chunk settings change (then it runs by itself), because every vector is different anyway.

**An incremental update** (`python index.py`, the default) keeps a **fingerprint** of each chunk's text (sha256: a short code made from the text; change one character and the code is completely different). It compares today's chunks with the index, chunk name by chunk name:

| | means | this week |
|---|---|---|
| added | a chunk name the index doesn't have yet | 1 (gift-wrapping) |
| changed | same name, different fingerprint: old row out, new row in | 2 (student-discount part 2, part 3) |
| deleted | a chunk name that has gone from the pages | 3 (price-matching parts 1–3) |
| metadata only | same text, only the details (the updated date) changed | 1 |
| unchanged | same name, same fingerprint | 77 |

Only added and changed chunks get new embeddings (3 this week, not 81), and not even those when the same text is already in the index under another name (its vector is reused; none this week). The result is the same index a full re-index gives: same chunks, same text, the same vectors (compared chunk by chunk). With nothing changed, it embeds nothing.

**Versions:** each update is one entry in `vectordb/history.json` (what it did, the counts, the time). `python index.py --versions` lists them; `python index.py --restore N` goes back to version N.

## Results (Mac Studio, 2026-12-28; the same 50 questions, tests13.json)

| index | rank score (MRR) | found in top 5 | old text still found for the changed questions |
|---|---|---|---|
| out of date (pages changed, index not) | 0.77 | 0.86 | 4 of 4 |
| after the incremental update | 0.88 | 0.94 | 0 of 4 |

After the update, Haiku gives the new code, says *"I don't know"* to price matching, and gives the gift wrapping price.

**One question got worse:** *Where is my parcel?* The order-tracking chunk with the answer (part 1) was 5th before the update and dropped out after it. The new gift-wrapping page says the price is left off the **parcel**, and *parcel* is the question's only content word, so keyword search pulled that chunk in and the right chunk fell out of the candidates. An update can move other results too, so run the test after each update.

## What changed in this folder

- `ingest.py`: says new / changed / same per page, removes docs whose source is gone, prints a summary line.
- `index.py`: incremental update by default (fingerprints, added / changed / deleted / metadata only), `--full`, a versioned index (`--versions`, `--restore N`), and a full re-index on its own when the embedding model or chunk settings change.
- `tests13.json`: video 12's tests with the new right answers, plus the policy items.
- `app.py`: unchanged from video 12. `judge.py` and `judge.md` are in `12-is-it-better`.
- No new packages.

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With less, use `RERANK=none` or the small re-ranker, and the smaller chat model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. New in this folder: the app itself, with the bge re-ranker loaded, used 1,125 MB (148 MB with `RERANK=none`), measured on a Mac Studio after one question |
| **Free disk space** | About 5.5 GB on macOS · about 8.5 GB on Windows · Linux: models plus Ollama | The chat model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). New: this folder's virtual environment is 1.2–1.4 GB (PyTorch is most of it), and the bge re-ranker downloads 1.1 GB (the small one: 88 MB), all measured on two Macs |
| **Software** | [Ollama](https://ollama.com) and Python 3.10 or newer | Three Python packages, `pypdf`, `lancedb` and `sentence-transformers` (all open source; the last one brings PyTorch), in a virtual environment. Plus the embedding model `nomic-embed-text`: 274 MB, and the re-ranker model (downloaded from Hugging Face on the first start) |
| **Internet** | For the downloads, including the re-ranker on the first start; and while it answers, if you use Claude | With Ollama, everything runs on your computer after the downloads |

Measured on a Mac and in a small Linux container (2 CPUs, 4 GB). **Windows has not been tested by us yet**; its numbers come from Ollama's documentation.

**This folder has been tested on macOS only so far** (Python 3.12, sentence-transformers 6.3.0). It needs nothing new to install: the same packages and models as video 9. The paid model needs an Anthropic API key (your own account, paid per token) and an internet connection while it answers. It uses nothing specific to one system, but PyTorch is a big download; check [pytorch.org](https://pytorch.org/get-started/locally/) if pip can't find a version for your computer.

**How fast to expect:** on a Mac Studio (M5 Max), the median reply took 0.37 s with `llama3.2` and 1.45 s with Claude Haiku 5.5 (64 replies each, one run). With Claude, the time depends on your internet connection too. For video 9's numbers: after the first question, a reply took about 0.4 s on an Apple M1 Pro laptop, and 5–15 s on the small 2-CPU Linux box (with the thread fix in Troubleshooting). The first question after starting is slower, because the model is loading: about 1.5 s on the Mac, about 26 s on the Linux box.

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
cd ai-support-assistant/13-keep-it-fresh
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
| `CITATIONS` | `on` | `off` gives video 10's prompt (no page numbers, no `Sources:` line), to compare |
| `REWRITE` | `chat` | `none` to search with the customer's last message only (video 9's way); `whole` to search with the whole chat glued together (no extra model call; worse on longer chats). With `chat`, a follow-up (any message after the first) is first rewritten by the chat model, using the chat so far and `rewrite.md`, so it says what it's about |
| `QUERIES` | `1` | Above 1, the chat model also writes `QUERIES - 1` other phrasings of the question (`phrasings.md`); each is searched and the lists are merged by rank. `3` added nothing on our questions, lost one, and is slower |
| `HYDE` | `off` | `on` also searches with a made-up answer the chat model writes (`hyde.md`). It added nothing on our questions, lost one, and is slower. The made-up answer is only used for searching, never shown |
| `RERANK` | `cross-encoder` | `none` to switch re-ranking off (video 8's way, and a much smaller app in memory) |
| `RERANK_MODEL` | `BAAI/bge-reranker-base` | `cross-encoder/ms-marco-MiniLM-L6-v2` is 12× smaller and faster; it scored lower on our questions. Any cross-encoder on Hugging Face that sentence-transformers can load works |
| `CANDIDATES` | `10` | How many chunks search finds before re-ranking. More = a better chance the answer is among them, but slower; 20 scored about the same as 10 for us |
| `DEDUP` | `1` (off) | Below 1 (for example `0.9`) skips chunks that similar to one already kept; search then fetches `CANDIDATES` chunks, so the prompt still gets `TOP_CHUNKS` of them. It didn't help on our questions with bge |
| `SEARCH_MODE` | `hybrid` | `meaning`, `keyword` or `hybrid` (video 8) |
| `CHUNK_SIZE` | `80` | You want bigger or smaller chunks (words). On our questions, 40 and 150 scored lower |
| `CHUNK_OVERLAP` | `20` | You want more or fewer words repeated between chunks. Must be smaller than `CHUNK_SIZE` |
| `TOP_CHUNKS` | `5` | You want more or fewer chunks in the prompt. More chunks = a bigger prompt |
| `EMBED_MODEL` | `nomic-embed-text` | You want another embedding model: `all-minilm` (smaller; scored lower on our questions), or one your provider offers. Run `ollama pull <name>` first for Ollama |
| `EMBED_BASE_URL` | same as `LLM_BASE_URL` | The embedding model runs on a different service from the chat model (note the `/v1`) |
| `EMBED_API_KEY` | same as `LLM_API_KEY` | Only for an embedding provider that needs a key |
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | The model runs somewhere else: another computer's Ollama or a provider's address (note the `/v1`) |
| `LLM_MODEL` | `llama3.2` | Replies are slow or memory is short: `llama3.2:1b`, or another model your service offers |
| `LLM_API_KEY` | empty | Only for a provider that needs a key (Claude does). Ollama doesn't. Put it in a private settings file, never in a shared one |
| `PORT` | `8200` | Something else is using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2). Empty (`TEMPERATURE=`) leaves it out of the request: needed for Claude Haiku 5.5, which rejects it |


**To use Claude Haiku 5.5 for the answers** (as in this video), set these five; everything else stays as it is:

| Setting | Value |
|---|---|
| `LLM_BASE_URL` | `https://api.anthropic.com/v1` |
| `LLM_MODEL` | `claude-haiku-5-5` |
| `LLM_API_KEY` | your Anthropic API key |
| `TEMPERATURE` | empty |
| `EMBED_BASE_URL` | `http://127.0.0.1:11434/v1` (embeddings stay on Ollama) |
| `EMBED_API_KEY` | empty |

Each reply costs a fraction of a cent (our whole test, 89 calls, cost $0.0135). Set a spending limit in your Anthropic account.

How to set one:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `RERANK=none python app.py` | `$env:RERANK="none"; python app.py` |

### Run the test

After `python ingest.py` and `python index.py` (as before):

```
python score_retrieval.py                       # search scores, free with Ollama (the follow-up rewrite uses LLM_*)
python score_retrieval.py --out scores.json     # also every test's chunks and ranks
```

One line per test, then the table by kind and the settings it used. To compare a setting, run it again with that setting changed, for example `RERANK=none python score_retrieval.py`.

To grade answers with the judge, first collect the app's replies to the tests as `{"<test id>": {"reply": "...", "pages": ["<chunk name>", ...]}}`, then:

```
python judge.py replies.json --out judged.json
```

The judge uses the model in `LLM_*` (Claude Haiku 5.5 in this series; see video 11's settings). Grading 50 replies cost about one cent.

### Build and run

```
python ingest.py
python index.py
python app.py
```

The first start downloads the re-ranker (1.1 GB for bge) and prints a warning about `HF_TOKEN` (see Troubleshooting). Then:

```
Opened table 'chunks' with 83 chunks · search: hybrid
Loading weights: 100%|██████████| 201/201 [00:00<00:00, 10834.51it/s]
Reranker: BAAI/bge-reranker-base, from the best 10 candidates · near-duplicates: 1.0
Rewrite: chat · phrasings searched: 1 · made-up answer (HyDE): off
Answer model: llama3.2 · citations: on · temperature: 0
Open http://localhost:8200
```

Every question prints a `search question:` line, a `retrieved:` line with the five chunks and their re-ranker scores, and a `usage:` line with the tokens. Ask *Do you recycle old shoes?* and look at the `Sources:` line under the reply; open the page it names and find the sentence. To compare, start it again with `CITATIONS=off` and ask the same question. With Claude, the start log says `Answer model: claude-haiku-5-5 · citations: on · temperature: not sent`.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| Answers still give an old policy | The index wasn't updated after the pages changed | Run `python ingest.py`, then `python index.py` |
| `settings changed … full re-index` | The embedding model or chunk settings changed | Normal: every vector is different, so it rebuilds |
| A test got worse after an update | A new or changed page moved other results | Read that test's search list; adjust the page or the question |
| Everything from video 12 (tests, judge) | | See [video 12's troubleshooting](../12-is-it-better/README.md#troubleshooting) |

## New words

Ingestion pipeline, re-indexing, fingerprint, incremental update. See [Glossary.md](Glossary.md).

Next: some pages are for one customer only.
