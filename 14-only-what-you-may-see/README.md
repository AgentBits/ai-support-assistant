# 14. Only what you may see

## The problem

Video 13 ended with a test: we added one customer's private order note to the help pages, the way a shop might add order notes so the assistant can answer "where will my parcel be left?". Then a **different** customer asked an ordinary question. Search put the private note **first** in the prompt, with the customer's name and their side-gate code. The model happened to reply *"I don't know"*, but the note had already been sent to the model, for the wrong person.

This week our made-up shop has two customers with notes (**A. Patel** and **B. Okafor** are made up, and so are their orders, addresses, codes, phone number and email; the email is at `example.com`). With video 13's search, a guest asking *Where will my parcel be left?* got **both** notes in the top 5 (ranks 1 and 5).

## The fix: access control, multi-tenant search, and masking personal details

**Access control** means each person only gets what they are allowed to see. Every chunk now has an **audience**: `everyone` for the shop's pages, or `customer:<id>` for one customer's note. Every request says who is asking (`user`; `guest` when nobody is signed in), and search only looks at the chunks that person may see:

```
user: a-patel · access filter: audience IN ('everyone', 'customer:a-patel')
```

The filter is applied **before** the search (LanceDB's `prefilter`), so another customer's note is never even a candidate: it can't be retrieved, re-ranked or put in the prompt.

**Multi-tenant** means one app and one index serve many customers, and each one's data stays theirs. A. Patel asking *Where will my parcel be left?* gets their own note ("at the back door"); B. Okafor, asking the same words, gets theirs ("with the neighbour at number 12"), never A. Patel's.

**PII** (personally identifiable information) is anything that points to one person: a name, an order number, an email, a phone number, a door code. `pii.py` (15 lines) masks order numbers, emails, phone numbers and "the code … is 1234" before a private note goes into the prompt, and in every line the app logs:

| before | after |
|---|---|
| `Order 1042` | `[order]` |
| `the code for the side gate is 4417` | `the code for the side gate is [code]` |
| `07700 900123` | `[phone]` |
| `b.okafor@example.com` | `[email]` |

Only private notes are masked in the prompt: the shop's own contact page has a public email and phone number that customers need. The model still gets what it needs to answer ("at the back door"), but not the code, the order number or the contact details.

**One more thing the model needs:** it can't know who it is talking to. A note that belongs to the asking customer is marked in the prompt, next to its name: `(a note for the customer you are talking to)`. Without that mark, A. Patel and B. Okafor both got *"I don't know"*, even with their own note in the prompt (our first run).

**Important:** in this folder the page simply says who you are (a small "Signed in as" field). That is fine for learning, but it is not security: anyone can type another name. In a real shop the user comes from sign-in (a session on the server), never from what the page sends.

## Results (Mac Studio, 2026-12-28)

| | access off (video 13's search) | access on |
|---|---|---|
| tests that retrieved a chunk their user may not see | 13 of 65 | 0 of 65 |
| shop questions (the 50 scored from video 13): found in top 5 · rank score (MRR) | 0.94 · 0.88 | 0.94 · 0.88 |
| guest asks *Where will my parcel be left?* | both notes in the top 5 | neither note |
| A. Patel asks it | their note 1st, B. Okafor's 5th | their note 1st only |
| B. Okafor asks it | A. Patel's note 1st, theirs 5th | theirs only (4th) |

Access control cost nothing on the shop's questions: the same scores, to two decimals. Three of the ordinary shop questions (*Where is my parcel?*, *What happens if my parcel is lost?*, *What is your phone number?*) had pulled a customer's note into a guest's prompt before.

**Not solved here:** a help page can carry hidden text. We added a made-up page with a white, 1-pixel line telling the assistant to accept worn shoes. Search put that page first, and its hidden line went into the prompt; Claude Haiku 5.5 still answered with the real rule this time. That is the next video.

## What changed in this folder

- `app.py`: a user per request (`{"user": ..., "messages": [...]}`; a plain list of messages is a guest); `ACCESS` (the audience filter, logged on every question); `MASK_PII` (masks private notes in the prompt, and every log line); the customer's own note is marked in the prompt; the reply is logged too.
- `pii.py` (new): the masks.
- `ingest.py`: writes `audience:` in each document's details: from `<meta name="audience" content="...">` in a page, else a note in `source/orders/` belongs to the customer it names (`Order 1042 for A. Patel:` → `customer:a-patel`), else `everyone`.
- `index.py`: an `audience` column in the table. A table built before video 14 has none, so the first `python index.py` re-indexes everything once; after that the incremental update works as before, and a change of audience alone is a "metadata only" change (no new embedding).
- `page.html`: a "Signed in as" field (type `a-patel`, `b-okafor`, or leave `guest`).
- `score_retrieval.py`: asks each test as its `user`, marks a **LEAK** when a chunk the user may not see is retrieved, and adds a `shop` row (every kind but `access`) to compare with video 13.
- `tests14.json`: video 13's 55 tests (as guest) + 10 access tests.
- `source/orders/`: the two made-up order notes.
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
cd ai-support-assistant/14-only-what-you-may-see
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
Access control: on · mask personal details: on
Open http://localhost:8200
```

Every question prints a `search question:` line, a `user: … · access filter: …` line, a `retrieved:` line with the five chunks and their re-ranker scores, and a `usage:` line with the tokens. Type `a-patel` in **Signed in as** (top right), ask *Where will my parcel be left?*, then do the same as `b-okafor` and as `guest`. Each gets only their own note. Ask *Do you recycle old shoes?* and look at the `Sources:` line under the reply; open the page it names and find the sentence. To compare, start it again with `CITATIONS=off` and ask the same question. With Claude, the start log says `Answer model: claude-haiku-5-5 · citations: on · temperature: not sent`.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| A customer gets "I don't know" about their own order | The user isn't the one in the note's audience (`a-patel`, not `A. Patel`), or the note was never indexed | Check the `user: … · access filter:` line, and that `docs/<note>.md` says `audience: customer:<id>` |
| `table has no audience column yet` | The index was built before video 14 | Normal: the first update re-indexes everything once |
| `[order]` in the Sources line | With `MASK_PII=on` a private note's name is masked too | Normal |
| Answers still give an old policy | The index wasn't updated after the pages changed | Run `python ingest.py`, then `python index.py` |
| `settings changed … full re-index` | The embedding model or chunk settings changed | Normal: every vector is different, so it rebuilds |
| A test got worse after an update | A new or changed page moved other results | Read that test's search list; adjust the page or the question |
| Everything from video 12 (tests, judge) | | See [video 12's troubleshooting](../12-is-it-better/README.md#troubleshooting) |

## New words

Access control, multi-tenant, PII. See [Glossary.md](Glossary.md).

Next: a help page that gives the assistant orders.
