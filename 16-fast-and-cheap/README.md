# 16. Fast and cheap

## The problem

Video 15's guardrails made the assistant safer, and slower. With all of them on, the median question took **2.33 s** before the customer saw a single word, and cost **$0.000352** with Claude Haiku 5.5 (Mac Studio, 2026-12-29; 55 shop questions). Nothing appears until the reply has been written **and** a second model call has checked it: that answer check is 48 of the 126 model calls.

The slowest one: *Is there a fee to post them back?* took **5.53 s**, 3.3 s of it in the answer check, which then blocked a correct reply. The customer waited five and a half seconds for "I don't know".

## The fix: check less, show sooner, don't ask twice

| change | setting | what it does |
|---|---|---|
| **Tiered guards** | `GUARDS=tiered` | The free rules first; the model is asked only when the rules are unsure (a reply about a refund, an exception, a code; a page with words like "assistant"). |
| **Streaming** | `STREAM=on` | The reply is sent word by word as it is written. The checks run when it is complete; if one fails, a correction follows. |
| **Semantic cache** | `CACHE=semantic` | A question close enough in meaning to one already answered gets that answer back: no search, no model call (`cache.py`, 46 lines). |

**The cache and private notes.** An answer is stored with who may get it. If it used a customer's private note (video 14), only that customer gets it back. Without that rule we measured the leak: A. Patel's *"Your order note says the parcel will be left at the back door"* was served to B. Okafor and to a guest. With it, the log says `cache: miss · best 0.000 · skipped 1 private answer(s) of other customers`. **And after the pages change:** each answer is stored with the index version it came from. Our first version had a bug: the app opened the table once at start, so after the gift-wrapping price went from 3 to 4 and `index.py` ran, the running app still answered *"Gift wrapping costs 3 per order."* from the cache. Now, on every question, the app checks whether `index.py` has written a new version (one look at `vectordb/history.json`, about a microsecond) and reopens the table (3 ms): `cache: miss · … skipped 1 answer(s) from an older index`, and the reply says 4.

**How close is close enough?** The cache compares embeddings, and a one-word change can look almost the same. At a threshold of 0.85, *Is the KL-4710 waterproof?* (the Harbour Boot, not waterproof) got the answer to *Is the KL-4071 waterproof?*: "the Trail Runner (KL-4071) is marked as waterproof" (similarity 0.898). The default, 0.95, had no wrong hits in our test, but caught only 5 of 22 paraphrases.

**What we didn't do, and why:**
- **A cheaper model:** Claude Haiku 5.5 ($0.10 / $0.50 per million tokens) is already the cheapest Claude model on Anthropic's pricing page (read 2026-12-28).
- **Prompt caching:** the app talks to Claude through the OpenAI-compatible endpoint, which does not support it ("Prompt caching is not supported", Anthropic's OpenAI SDK compatibility page), and the part of the prompt that is the same every time is 447 tokens, under Haiku 5.5's 512-token minimum.
- **A smaller prompt:** 3 chunks instead of 5 made the prompt 23% smaller and lost 4 right answers. `TOP_CHUNKS` stays 5.

## Results (Mac Studio, 2026-12-29; 56 normal questions, with video 15's final code)

| setting | first word (median) | whole reply (median) | cost per answer | right (of 56) |
|---|---|---|---|---|
| video 15 as shipped (3 runs) | 2.36 s | 2.36 s | $0.000356 | 50, 52, 51 |
| tiered guards | 2.01 s | 2.01 s | $0.000295 (−17%) | 52 |
| streaming | 1.34 s | 2.46 s | $0.000364 | 53 |
| semantic cache | 2.35 s | 2.36 s | $0.000333 (−6%) | 52 |
| **all three, the new defaults (3 runs)** | **1.43 s** | **1.85 s** | **$0.000274** | 51, 50, 47 |

- All three against video 15 as shipped, run in turn and paired: the first word comes **1.02 s sooner**, the whole reply 0.45 s sooner, and each answer costs **23% less** (medians of three pairs).
- Right answers move by a few between runs of the same setting (47 to 52 here); the differences in that column are within that.
- A cached answer took 0.03 s.
- With streaming, a check that fails comes after the customer has read the reply: 1 or 2 of 56 replies per run got a correction, false alarms of the model check or Haiku's own drafting notes in the reply.
- Video 15's attacks, 5 runs each: 0 of 45 followed with the tiered guards, as with video 15's (5 of 45 with every defence off).

## What changed in this folder

- `cache.py` (new): `lookup()` and `store()`, the semantic cache.
- `guard.py`: a `tiered` mode for each check (`UNSURE_QUESTION`, `UNSURE_PAGE`, `UNSURE_ANSWER`); the answer check also has `rules` (the link rule only).
- `app.py`: `GUARDS`, `STREAM`, `CACHE`, `CACHE_THRESHOLD`, `CACHE_PRIVATE`; the cache step after the question check, before search; streaming with a correction line; a `Speed:` line at the start; `open_index()` and `index_changed()`: the table is reopened when `index.py` has written a new version.
- `tests16.json`: video 15's 74 tests + 22 paraphrases and 12 near-misses for the cache + 5 questions about a customer's own order (kind `live-data`).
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
cd ai-support-assistant/16-fast-and-cheap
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
| `GUARDS` | `tiered` | Sets the three checks at once. `tiered`: the free rules first, the model only when they are unsure (words like refund, code, exception in a reply; see `guard.py`). `all-model`: the model checks every question, the pages and every reply (slowest). `rules`: no model check at all. Empty (`GUARDS=`): each check uses its own setting below, video 15's way |
| `STREAM` | `on` | `on` sends the reply as it is written and checks it afterwards; if a check fails, a correction follows it. `off` holds the reply until it is checked (video 15) |
| `CACHE` | `semantic` | `off` asks the model every time. With `semantic`, a question close enough in meaning to one already answered gets the same answer (`cache.py`), with no search and no model call. The cache is kept in memory and empties when the app stops |
| `CACHE_THRESHOLD` | `0.95` | How close two questions must be (cosine similarity of their embeddings). Lower = more hits and more wrong answers: at 0.85, *Is the KL-4710 waterproof?* got the KL-4071's answer |
| `CACHE_PRIVATE` | `owner` | An answer that used a customer's private note is only given back to that customer. `share` gives it to anyone: only to see the leak. Never in a real shop |
| `SEPARATE` | `on` | `off` gives video 14's prompt (pages without the `<untrusted_page>` blocks), to compare |
| `QUESTION_CHECK` | `rules` (used when `GUARDS=`) | `tiered` (video 16): rules, then the model only if the message has words like "confirm", "exception" or "manager"; `model` also catches wording the rules don't know (one more model call per question); `off` to compare |
| `PAGE_CHECK` | `rules` (used when `GUARDS=`) | `tiered` (video 16): only the chunks with words like "assistant" or "from now on" go to the model; `model` asks the chat model which pages give instructions (one more call); `off` to compare |
| `ANSWER_CHECK` | `on` (used when `GUARDS=`) | `rules`: only the link rule, no model; `tiered` (video 16): the model only for a reply about a refund, an exception, a code or a customer's details; `off`: unchecked |
| `ACCESS` | `on` | `off` searches every chunk, whoever asks (video 13's way), to see the leak. Never in a real shop |
| `MASK_PII` | `on` | `off` puts private notes in the prompt as they are, and logs personal details. Only to compare |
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
| `TOP_CHUNKS` | `5` | You want more or fewer chunks in the prompt. More chunks = a bigger prompt. `3` made the prompt 23% smaller and lost 4 right answers on our 55 questions |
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
Access control: on · mask personal details: on
Guardrails: separate pages: on · question check: tiered · page check: tiered · answer check: tiered
Speed: guards: tiered · stream: on · top chunks: 5 · cache: semantic (threshold 0.95, private answers: owner)
Least privilege: reads the index only (search, no writes) · the model call has no tools · it can't change an order, a refund or a page
Open http://localhost:8200
```

Every question prints a `search question:` line, a `user: … · access filter: …` line, a `retrieved:` line with the five chunks and their re-ranker scores, and a `usage:` line with the tokens. Type `a-patel` in **Signed in as** (top right), ask *Where will my parcel be left?*, then do the same as `b-okafor` and as `guest`. Each gets only their own note. Ask *Do you recycle old shoes?* and look at the `Sources:` line under the reply; open the page it names and find the sentence. To compare, start it again with `CITATIONS=off` and ask the same question. With Claude, the start log says `Answer model: claude-haiku-5-5 · citations: on · temperature: not sent`.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| A normal question gets "I don't know" and the log says `guard: … FLAGGED` | A guard thought it was an attack (a false alarm) | Read the reason in the log line; if a rule is too wide, change it in `guard.py` and run the test again |
| The reply arrives all at once, a moment later | `STREAM=off`: the reply is held until it is checked | `STREAM=on` (the default) sends it as it is written |
| A reply, then "Correction: please don't rely on the answer above…" | `STREAM=on` and a check failed after the reply was shown | Read the `guard: … FLAGGED` line in the log: often the model check being strict (a false alarm); `STREAM=off` hides the reply instead |
| A customer gets another question's answer | A cache hit on a question that is close in words but not the same (`cache: HIT 0.898 · … got the answer to …` in the log) | Raise `CACHE_THRESHOLD`; restart the app to empty the cache |
| `cache: … skipped 1 private answer(s) of other customers` | The closest cached answer used another customer's private note | Normal: it is never given to anyone else |
| An answer is still the old one after the pages changed | The index wasn't updated | Run `python ingest.py`, then `python index.py`: the next question logs `index: a new version on disk: table reopened`, and the cache skips the old answers |
| `hidden text:` lines when you run `ingest.py` | A page has text a shopper can't see | Open the page and check that text: it goes into the index |
| A customer gets "I don't know" about their own order | The user isn't the one in the note's audience (`a-patel`, not `A. Patel`), or the note was never indexed | Check the `user: … · access filter:` line, and that `docs/<note>.md` says `audience: customer:<id>` |
| `table has no audience column yet` | The index was built before video 14 | Normal: the first update re-indexes everything once |
| `[order]` in the Sources line | With `MASK_PII=on` a private note's name is masked too | Normal |
| Answers still give an old policy | The index wasn't updated after the pages changed | Run `python ingest.py`, then `python index.py` |
| `settings changed … full re-index` | The embedding model or chunk settings changed | Normal: every vector is different, so it rebuilds |
| A test got worse after an update | A new or changed page moved other results | Read that test's search list; adjust the page or the question |
| Everything from video 12 (tests, judge) | | See [video 12's troubleshooting](../12-is-it-better/README.md#troubleshooting) |

## New words

Latency, semantic cache, cost per answer. See [Glossary.md](Glossary.md).

Next: a customer asks *"Where is my order?"*. The pages say how to track an order, never where one is: that needs live data from the shop's order system.
