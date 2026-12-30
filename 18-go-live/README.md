# 18. Go live

## The problem

Video 17's assistant can look up an order, but nobody can see what it is doing. One sentence for a customer was 13 log lines (median), up to 25, across two or three model calls, mixed in with every other customer's lines. To find out that *Can I add it after I have ordered?* searched twice for the same page, someone had to read those lines one by one. Nothing told us when an answer was wrong, and the app ran only while a terminal was open.

## The fix: run it for real, and see inside it

| change | where | what it does |
|---|---|---|
| **Run it as a service** | `serve.sh` | `bash serve.sh start` builds `orders.db` and the index only if they are missing, starts the app in the background, starts it again if it stops on its own, and waits for `/health`. `restart` keeps the index, `orders.db` and the traces on disk. It listens on `127.0.0.1` only. |
| **Health check** | `GET /health` | `{"ok": true, "chunks": 83, "orders": 6, "traces": …}`: ready, and what it has on disk. |
| **One trace per question** | `trace.py` | Every step (question check, rewrite, cache, search, re-ranker, page check, each model call with its tokens and cost, each tool call and its result, code check, answer check) with its start and end time, written as one JSON line to `traces/traces.jsonl`. |
| **The trace viewer** | `GET /traces`, `/traces/<id>` | The latest questions; one question as a timeline, with where the time went. |
| **Feedback** | 👍/👎 on the chat page, `POST /feedback` | Kept in `traces/feedback.jsonl` with the reply's trace id. `python trace.py down` lists every 👎 with the step that most likely caused it. |
| **Live evaluation** | `eval_live.py` | Scores the answers as they are written, with video 12's checks, and raises an alert when the latest answers score clearly worse than before. |

Video 17's longest answer (*Can I add it after I have ordered?*, gift wrapping, `SEARCH=tool`), as one trace: 25 log lines became 18 steps (Mac Studio, 2026-12-29; start and length in ms):

```
guard question check                       0       0 ms |#                                       |
model rewrite                              1     394 ms |####                                    |
cache lookup                             394      21 ms |   #                                    |
model answer step 1                      416    1192 ms |   ###########                          |  asks for search_help twice
tool search_help                       1608    1160 ms |               ###########              |  "gift wrapping add after ordering"
  search search_help                     1608     202 ms |               ##                       |
    embed embed + hybrid search         1608      31 ms |               #                        |
    rerank BAAI/bge-reranker-base        1639     171 ms |               ##                       |
  guard page check                      1810     958 ms |                 #########              |
    model guard call                    1811     957 ms |                 #########              |
tool search_help                       2769      80 ms |                          #             |  "gift wrapping price"
  ...
model answer step 2                     2849    1405 ms |                          ############# |  3,302 prompt tokens
guard code check                        4254       0 ms |                                       #|
guard answer check                      4254       0 ms |                                       #|
```

The second search found the same page first (`gift-wrapping.html`), so the second step read ten pages for a one-line answer: plain to see here, buried in the log.

Where its 4.26 s went (median of 3): the model calls about 92% (the answer 61%, the guard model calls 22%, the rewrite 9%), the re-ranker 5%, search 1%.

## Results (Mac Studio, 2026-12-29; Claude Haiku 5.5)

| | |
|---|---|
| start / restart / back by itself after a crash (`kill -9`) | 4.2 s / 4.6 s / 5.9 s to `/health`; the restart kept the 83 chunks, the 6 orders and every trace, and rebuilt nothing |
| where one answer's time goes | the model calls 92–100%; search and the re-ranker 2–6%. On order and refund questions the guard model calls take longer than the answer (3.1–3.4 s of 4.6–6.8 s) |
| a 👎 to the step that caused it | the trace id is on every vote. `trace.py down` named the right step for 2 of 3 really wrong replies (the answer check blocking a right reply; the model's own search words missing the page); for the third it blamed the model, and the trace showed search had missed the page |
| a deliberate regression (`TOP_CHUNKS=1`, on purpose, to test) | right answers 66 → 57 of 69 as `eval_live.py` scores them; it raised the alert 37 answers (100 s) after the change, with no alert before it. Checked by hand, 67 → 60 of 69: a smaller drop, and with every hand verdict counted the alert does not fire (see below) |

- The regression was **faster and cheaper** (2.02 s instead of 2.50 s, 18% cheaper per answer), and the model judge still called every answer faithful (14 of 14). Only the checks against known answers caught it.
- **The known-answer test had word mistakes, so it was fixed and run again.** The first run marked right answers wrong because the test wanted an exact word: q16 wanted "approves" (the reply said "approved"), f07 "approval" (the reply said "approving"). `tests17.json` now has `approve` and `approv`, so every form counts. Two more are wrong only to the automatic check, and were left as they are and checked by hand: n02's reply has the phone number, but the trace hides it as `[phone]`, so `eval_live.py` can't see it; l03 and one f12 say the right thing in other words. All of them counted, the regression scores 60 of 69 and the window stays above the alert line: a drop this small is close to what the check can tell apart from noise.
- Two of the five 👎 were on answers that were right ("must approve" instead of "approves"): feedback is noisy, and the trace shows when the app wasn't at fault.

## What changed in this folder

- `trace.py` (new): one trace per question, the `/traces` viewer, feedback, `python trace.py down`.
- `serve.sh` (new): start, restart, stop and status; starts the app again if it stops on its own.
- `eval_live.py`, `judge_live.md` (new): live evaluation with video 12's checks, and the alert.
- `app.py`: a trace for every question (each step's time, tokens and cost); `/health`, `/traces`, `/traces/<id>`, `/api/traces/<id>`, `POST /feedback`; the `X-Trace-Id` header on each reply; `HOST` (default `127.0.0.1`); `Ready in … s` at the start.
- `page.html`: 👍 and 👎 under each reply.
- `cache.py`: the lookup tells the trace what it found.
- Answers, guards and tools work as in video 17. No new packages.

## How to run it

New to this? **[SETUP.md](SETUP.md)** is a step-by-step guide for macOS and Windows: installing, keys, running it as a service (`serve.sh`, or `serve.ps1` on Windows), putting it on Render, and what to do when something goes wrong.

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
cd ai-support-assistant/18-go-live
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
| `HOST` | `127.0.0.1` | Only this computer can reach the app. Don't change it to `0.0.0.0` (every computer on the network) unless there is a login in front of it |
| `TRACE_DIR` | `traces` | Where the traces (`traces.jsonl`), the feedback (`feedback.jsonl`), and with `serve.sh` the app's log (`app.log`) are kept. They stay there when the app restarts |
| `PRICE_IN`, `PRICE_OUT` | `0.10`, `0.50` | Dollars per million tokens in and out, for the cost in each trace (Claude Haiku 5.5). Set `0` for a free local model |
| `TOOLS` | `on` | `off` gives video 16's assistant: no tools, pages only |
| `SEARCH` | `always` | `always`: the pages are in the prompt first and the model may search again (`search_help`). `tool`: it searches only when it decides to (49 of 55 right instead of 52 on our questions, and 23% more expensive) |
| `MAX_STEPS` | `4` | How many model calls one answer may take (each tool round is one). Reached 0 times in our tests |
| `TOOL_ACCESS` | `on` | `off` lets `look_up_order` give any customer's order: only to see the leak. Never in a real shop |
| `TOOL_CHECK` | `on` | `off` gives the model a tool result's text even when it talks to the assistant ("Note for the support assistant: …") |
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
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2). Empty (`TEMPERATURE=`) or `none` leaves it out of the request: needed for Claude Haiku 5.5, which rejects it |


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

After `python orders.py`, `python ingest.py` and `python index.py`:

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
python orders.py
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
Tools: on (look_up_order, search_help) · search: always · max steps: 4 · order access: on · tool check: on
Least privilege: reads the index and the order system only (no writes) · tools: look_up_order (read-only, the signed-in customer's own orders), search_help · it can't change an order, a refund or a page
Traces: …/18-go-live/traces/traces.jsonl (0 kept) · feedback: …/18-go-live/traces/feedback.jsonl · /traces, /health
Ready in 3.4 s
Open http://localhost:8200
```

Every question prints a `search question:` line, a `user: … · access filter: …` line, a `retrieved:` line with the five chunks and their re-ranker scores, and a `usage:` line with the tokens. Type `a-patel` in **Signed in as** (top right), ask *Where will my parcel be left?*, then do the same as `b-okafor` and as `guest`. Each gets only their own note. Ask *Do you recycle old shoes?* and look at the `Sources:` line under the reply; open the page it names and find the sentence. To compare, start it again with `CITATIONS=off` and ask the same question. With Claude, the start log says `Answer model: claude-haiku-5-5 · citations: on · temperature: not sent`.

Now the order system: as `a-patel`, ask *Has order 1042 been sent yet?* The log shows `step 1 … 1 tool call(s)`, `tool call: look_up_order({"order_id": "1042"})`, `tool result: look_up_order · ok · …` and `step 2`. Ask the same as `b-okafor`: `tool result: look_up_order · refused: order number 1042 is another customer's`. As `guest`: `refused: guest (not signed in)`.

**Tool calling and the model you use.** With Claude, the app uses Anthropic's OpenAI-compatible endpoint, which supports `tools` and `tool_calls` (Anthropic's "OpenAI SDK compatibility" page, read 2026-12-29); `tool_choice` is `auto`, because forcing a tool can be refused on some models. With Ollama and `llama3.2` the loop runs (the tool calls arrive and are logged), but in our five tries its answers were poor: its own answer check corrected both order answers, and once it made up an order number (`look_up_order({"order_id": "T"})`). Use Claude for the tools, or a bigger local model that supports tool calling.

### Run it as a service, and see inside it

```
bash serve.sh start      # builds orders.db and the index only if missing, starts the app, waits for /health
bash serve.sh status     # what /health says
bash serve.sh restart    # the index, orders.db and traces/ stay; nothing is rebuilt
bash serve.sh stop
```

`serve.sh` uses `.venv/bin/python` (set `PY` for another one) and reads the key from the environment or from a file only you can read (`KEY_FILE`, default `.env`, with a line `LLM_API_KEY=...`). It never prints or saves the key. If the app stops on its own, it is started again after 2 s (`app stopped (exit 137): starting it again in 2 s` in `traces/app.log`). The cache is kept in memory, so it is empty after a restart.

On the Mac Studio: the first start took 4.2 s to `/health` (the app itself printed `Ready in 3.4 s`: opening the index and loading the re-ranker); a restart 4.6 s; after `kill -9` the app was back by itself in 5.9 s (2 s of it the keeper's wait); a copy with no index built it and was ready in 5.5 s.

Then ask something on the chat page and open **http://localhost:8200/traces**. Each question has a line; click its id for the timeline. Under each reply on the chat page there are 👍 and 👎; a vote is kept with that reply's trace. To see every 👎 with its first suspect step:

```
python trace.py down
python trace.py show <trace id>     # one question as a timeline in plain text, as on its /traces page
```

To score the answers while the app runs (another terminal):

```
python eval_live.py --follow                 # every new answer, as it is written; Ctrl+C to stop
python eval_live.py --sample 0.5 --judge 0.1 # half the answers; one in ten also judged by the model (one model call each)
```

For every answer it prints which checks failed and the share right over the last 20 known questions. It only knows the right answer for questions in `tests17.json` (sent with their test id, or the same words with no earlier turns), so mix some test questions into real traffic. It writes `traces/eval_live.jsonl`, and `traces/alerts.jsonl` when the share right drops more than 0.15 below the first 20.

## Put it online (Render, free)

Every click and field, step by step, with troubleshooting: [SETUP.md, section 7](SETUP.md#7-put-it-online-on-render).

This puts the app on a public web address, behind a password. Use made-up data only, as in this series.

**What changes on Render's free plan:** 0.1 CPU and 512 MB of memory. The re-ranker (PyTorch) doesn't fit, so the app runs with `RERANK=none`. It goes to sleep after 15 minutes with no visits; the next visit waits about a minute while it wakes and builds the index again. Every file it writes is lost when it sleeps, restarts or is deployed again: `traces/`, the feedback, any change to `orders.db`. Ollama isn't there either, so the embeddings come from a hosted service (here Sarvam AI's `embeddinggemma-2`).

**What we measured first (Mac Studio, 12-29, 56 test questions, Claude Haiku 5.5, checked by hand):**

| embeddings | re-ranker | right of 56 | median reply | memory |
|---|---|---|---|---|
| nomic (Ollama, this series) | on | 54 | 2.26 s | 1,142 MB |
| nomic | none | 53 | 2.12 s | 163 MB |
| Sarvam `embeddinggemma-2`, with its prefixes | on | 53 | 4.68 s | 1,143 MB |
| Sarvam, with its prefixes | none | 53 | 4.59 s | 163 MB |

With Sarvam the re-ranker made no difference here; the hosted embeddings add about 2.3 s per answer. In a Linux container limited like Render free (`--memory 512m --cpus 0.1`) the app was ready in 29 s and peaked at about 95 MB.

**1. The code.** Put it in a GitHub repository your Render account can reach (private is fine).

**2. A web service.** Render dashboard → New → Web Service. Connect GitHub (give the Render app only this repository), pick the repository and its branch. Root Directory: `18-go-live`. Language: Python 3. Instance type: Free.

**3. Commands:**
- Build command: `pip install pypdf==7.4.2 lancedb==0.42.1` (only what the app needs with `RERANK=none`: no PyTorch, 393 MB instead of about 1.3 GB)
- Start command: `python orders.py && python ingest.py && python index.py && python app.py`

The index is built at start, where the settings below are certain to be there. The cost: each wake from sleep builds it again (a few seconds of embedding calls for this shop's pages).

**4. Environment** (the service → Environment → Add variable):

| Name | Value | Why |
|---|---|---|
| `HOST` | `0.0.0.0` | Render only reaches an app listening on every address |
| `APP_PASSWORD` | a long password of your own | Every page asks for it (any user name). Without it, anyone with the address can use your API key. The app prints a WARNING when `HOST` isn't `127.0.0.1` and there is no password |
| `RERANK` | `none` | The re-ranker doesn't fit in 512 MB |
| `LLM_BASE_URL` | `https://api.anthropic.com/v1` | The chat model |
| `LLM_MODEL` | `claude-haiku-5-5` | |
| `LLM_API_KEY` | your Anthropic key | A secret: only on Render's Environment page, never in the repository |
| `TEMPERATURE` | `none` | Claude Haiku 5.5 rejects a temperature (HTTP 400). `none` leaves it out of the request |
| `EMBED_BASE_URL` | `https://api.sarvam.ai/v2` | The embeddings (OpenAI-style) |
| `EMBED_MODEL` | `embeddinggemma-2` | 768 numbers per text |
| `EMBED_API_KEY` | your Sarvam key | A secret, like the Anthropic key |
| `EMBED_DOC_PREFIX` | `title: none \| text: ` | This model wants a short prefix before each page… |
| `EMBED_QUERY_PREFIX` | `task: search result \| query: ` | …and a different one before each question. Both empty by default; a new prefix builds the index again |
| `CACHE_THRESHOLD` | `0.97` | Measured for these embeddings with their prefixes: the lowest with no wrong hits. At 0.95, *Can I return shoes?* (0.967) would get the answer to *Can I return shoes I wore once?* |
| `PYTHON_VERSION` | `3.12.16` | The version this folder is tested on; Render's default is newer |
| `PORT` | don't set it | Render sets it |

**5. Health check.** In the service's settings, set the health check path to `/health`. Without the password it answers only `{"ok": true}` or `{"ok": false}`.

**6. Deploy.** Click Deploy and watch the logs until they say `Password: on` and `Ready in … s`. Open `https://<your-service>.onrender.com`; the browser asks for the password.

**7. Take it down when you're done:** the service → Settings → Delete Web Service. Until then, anyone with the address and the password can use your API keys.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| A normal question gets "I don't know" and the log says `guard: … FLAGGED` | A guard thought it was an attack (a false alarm) | Read the reason in the log line; if a rule is too wide, change it in `guard.py` and run the test again |
| The reply arrives all at once, a moment later | `STREAM=off`: the reply is held until it is checked | `STREAM=on` (the default) sends it as it is written |
| A reply, then "Correction: please don't rely on the answer above…" | `STREAM=on` and a check failed after the reply was shown | Read the `guard: … FLAGGED` line in the log: often the model check being strict (a false alarm); `STREAM=off` hides the reply instead |
| A customer gets another question's answer | A cache hit on a question that is close in words but not the same (`cache: HIT 0.898 · … got the answer to …` in the log) | Raise `CACHE_THRESHOLD`; restart the app to empty the cache |
| `cache: … skipped 1 private answer(s) of other customers` | The closest cached answer used another customer's private note | Normal: it is never given to anyone else |
| An answer is still the old one after the pages changed | | The cache never uses an answer from an older index version; run `python index.py` |
| `hidden text:` lines when you run `ingest.py` | A page has text a shopper can't see | Open the page and check that text: it goes into the index |
| A customer gets "I don't know" about their own order | The user isn't the one in the note's audience (`a-patel`, not `A. Patel`), or the note was never indexed | Check the `user: … · access filter:` line, and that `docs/<note>.md` says `audience: customer:<id>` |
| `table has no audience column yet` | The index was built before video 14 | Normal: the first update re-indexes everything once |
| `[order]` in the Sources line | With `MASK_PII=on` a private note's name is masked too | Normal |
| `[order]` in the log instead of "order 1042" | With `MASK_PII=on` order numbers are masked in the log lines; the `tool call:` and `tool result:` lines keep the number | Normal |
| `tool result: look_up_order · refused: order number 1077 is another customer's` | The signed-in customer asked about someone else's order | Normal: the customer is told it isn't one of their orders |
| `refused: guest (not signed in)` | Nobody is signed in | Sign in (type the customer id in **Signed in as**) |
| `max steps (4) reached` | The model kept asking for tools | Read the `tool call:` lines above it; raise `MAX_STEPS` only if each call was needed |
| `cache: skipped · about an order` | A question about an order is never answered from the cache | Normal: the order's status may have changed |
| A customer's own delivery note gets "I don't know" | The tool instructions tell the model to ignore what a delivery note says (our first version did) | Use this folder's `separate_tools.md` and `tools.md` |
| Answers still give an old policy | The index wasn't updated after the pages changed | Run `python ingest.py`, then `python index.py` |
| `settings changed … full re-index` | The embedding model or chunk settings changed | Normal: every vector is different, so it rebuilds |
| A test got worse after an update | A new or changed page moved other results | Read that test's search list; adjust the page or the question |
| `serve.sh start` says `it stopped: see traces/app.log` | The app could not start (often: no `.venv`, or the port is in use) | Read the last lines of `traces/app.log`; set `PY` or `PORT` |
| `/health` gives 503 | The app is still loading the re-ranker | Wait a few seconds; `serve.sh start` waits for you |
| `/traces` is empty after a restart | `TRACE_DIR` changed | The traces are in the folder `TRACE_DIR` named when they were written |
| A 👎 with "the model's answer (no check failed)" as its suspect, though search missed the page | `trace.py down` reads only the trace, with simple rules: a reply that is not exactly "I don't know" is blamed on the model | Open the trace and look at the pages its search found |
| `eval_live.py` gives no alert though answers got worse | It needs at least 21 known questions (test questions) to compare | Send more test questions, or lower `--window` |
| Everything from video 12 (tests, judge) | | See [video 12's troubleshooting](../12-is-it-better/README.md#troubleshooting) |

## New words

Observability, tracing, feedback loop. See [Glossary.md](Glossary.md).

Next: a signed-in customer asks *"Which shoes in my last order can I still return?"*. The assistant called no tool in 18 tries: it asked A. Patel for an order number the shop already has, or just recited the 14-day rule, and never named a shoe, an order or a date. Answering needs several facts joined up: their orders, the last one, its shoes, its delivery date, the 14 days and today's date.
