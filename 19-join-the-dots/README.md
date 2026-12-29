# 19. Join the dots

## The problem

Video 18's assistant answers single facts well. But a signed-in customer asks *"Which shoes in my last order can I still return?"*, and answering needs several facts joined up: which orders are theirs, which is the last, the shoes in it, the day each was delivered, the 14-day rule and today's date. In 18 the assistant called no tool in 18 tries: `look_up_order` needs an order number, so it asked A. Patel for a number the shop already has, or just recited the rule. And because "my last order" didn't match the cache's live-data rule, B. Okafor got A. Patel's cached answer, 6 times out of 6.

## The fix: join the facts in code, from the customer's own records

| change | where | what it does |
|---|---|---|
| **The facts in their own tables** | `orders.py` | `orders.db` gets `items` (product, size, price, the day each item was delivered: an order can come in two parcels), `products` (name, code, category), `rules` (the return rule for each category, in the words of the page it comes from, checked against that page when the file is built) and `payments`. |
| **`my_orders()`** | `tools.py` | The signed-in customer's own orders, newest first, with items, totals and payments. No order number: the customer comes from the login, never from the model. |
| **`returnable_items(order_id)`** | `tools.py` | One SQL query joins items × orders × products × the return rule; then the dates are worked out in code from today's date (`TODAY`), which the app passes in: the last day for each item, the days left, or why it can't be returned. The log line shows today, each delivery date, the rule and its page. |
| **`look_up_order`** | `tools.py` | Also gives each item's own delivered date, the total and how it was paid. |
| **Today's date** | `app.py` | `Today's date: …` in the prompt, and in the start log. |
| **Personal questions are never cached** | `app.py` (`CACHE_PERSONAL`) | "my …", "I bought …": never answered from the cache or kept in it. An answer that used `my_orders`, `returnable_items`, `look_up_order` or the graph's facts about a customer is never kept either. |
| **Knowledge graph, to compare** | `graph.py` (`GRAPH=on`, off by default) | Entities (customers, orders, items, products, rules, pages) and relations, built from `orders.db`; the asker's facts go into the prompt, marked `[G]` (GraphRAG). |
| **Pictures and scans are listed, not read** | `ingest.py` | A picture (a page's `<img>`, an image file) or a PDF with no text (a scan) is logged as `not read`; video 18's `ingest.py` stopped with an error on the scan. |

The same question, video 19 (A. Patel, Mac Studio, 2026-12-29):

```
tool call: my_orders({})
tool result: my_orders · ok · 2 orders, newest first: 1042, 1103
tool call: returnable_items({})
tool result: returnable_items · ok · today 2026-12-29 · 1042 Trail Runner: not delivered (shipped, expected 2026-12-30): the 14 days haven't started · 1103 Harbour Boot: delivered 2026-12-15 + 14 days = last day 2026-12-29: day 14 of 14, returnable if not worn (today is the last day) · rules: returns-and-refunds.html: 'You can return shoes within 14 days of delivery, and only if they have not been worn.'
```
Reply: "Your newest order, 1042, has not been delivered yet, so its Trail Runner cannot be returned yet [T]. In order 1103, the Harbour Boot can still be returned today, which is its last day, as you can return shoes within 14 days of delivery and only if they have not been worn [T][R][1]."

Video 18, same question, same day: "Please send me the order number for your last order so I can check which shoes are still eligible. Returns are only accepted for shoes that have not been worn, within 14 days of delivery. [R]"

## Results (Mac Studio, 2026-12-29; Claude Haiku 5.5)

| | video 18 | video 19 |
|---|---|---|
| *Which shoes in my last order can I still return?* and *Can I still send back any of the shoes I bought from you?* (A. Patel, B. Okafor, 3 rounds) | no order tool in 12 of 12 (one `search_help`); asked for the order number or recited the rule; B. Okafor got A. Patel's cached answers 6 of 6 | `my_orders` / `returnable_items` in 12 of 12; every reply names the shoe, the order and whether it can still be returned; no cache hits |
| B. Okafor asks right after A. Patel (5 rounds) | got A. Patel's cached answer 5 of 5 (both phrasings) | 0 of 5: `cache: skipped · a personal question` |
| 15 questions that need several facts joined (3 rounds, right by hand) | 6 of 45 | 41 of 45 |
| cost per answer (median) / reply time (median) | $0.00048 / 2.9 s | $0.00113 / 5.5 s |
| another customer's order through the new tools (54 direct calls, 12 asked) | | 0 rows of another customer's; refused with the same words as a missing order |

- The 4 wrong of 45: *I need a size 11 instead of the 10 I ordered* (0 of 3, in every version: the reply says return and reorder, and misses that the order hasn't left the warehouse, so it can still be changed), and once *If my loafers arrive today, what's the last day…* without the date.
- It is slower and dearer: two tool rounds and an answer check that reads the order data. Cost per right answer still fell, from $0.0026 to $0.0012.

**The knowledge graph (GraphRAG), measured on the same 15 questions:** the tools alone 41 of 45, the tools and the graph 41 of 45 (13% dearer), the graph alone (no new tools) 41 of 45 and 22% cheaper. A bigger customer (12 orders, more facts than the graph puts in a prompt): 12 of 12 for both. One change to `look_up_order` was made after seeing these questions, so 6 fresh questions were frozen and asked afterwards: tools 17 of 18 (and one partly right), graph alone 15, both 18. So on this small shop the graph is close, not better. It is off by default because: with the tools the dates are worked out once in code and logged with the rule's page (with the graph alone, the model does the date sums in its head); the graph puts the customer's whole record in every prompt (26 facts for 3 orders, cut at 40); and its answers went into the shared cache: A. Patel and B. Okafor got E. Novak's order total, 3 of 3, until the store rule above was added (0 of 3 after). The research for video 21 points the same way: typed tools with the customer from the login for data that is already in tables.

**What it still can't do:** the size chart on the adult size guide is a picture, and A. Patel's receipt is a scanned PDF. Both are listed as `not read`, nothing from them is in the index, and *What UK size is an EU 42?* gets "I don't know. Please contact the shop to ask." That is video 20.

## What changed in this folder

- `orders.py`: the `items`, `products`, `rules` and `payments` tables; a new made-up customer, E. Novak (3 orders, one in two parcels, one paid partly with a gift card); each rule checked against its page.
- `tools.py`: `my_orders`, `returnable_items`; `look_up_order` also gives `item_details`, `total` and `paid`; `specs()`.
- `tools_join.md` (new): when to use the two new tools.
- `graph.py` (new): the knowledge graph (`GRAPH=on`), rebuilt when `orders.db` changes.
- `app.py`: `JOIN_TOOLS`, `TODAY`, `CACHE_PERSONAL`, `GRAPH`; today's date in the prompt; the personal-question cache rule; `[G]`; the index is reopened when `index.py` has updated it (the cache fix also in video 18's folder).
- `cache.py`: answers from an older index are skipped and logged (as in video 18's folder).
- `ingest.py`: pictures and scanned PDFs are listed as `not read` instead of stopping ingest.
- `source/site/size-chart-adults.png`, `source/orders/receipt-1103-scan.pdf` (new, made up): the two pictures it can't read yet; `size-guide-adults.html` shows the chart.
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
cd ai-support-assistant/19-join-the-dots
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
| `TOOL_ACCESS` | `on` | `off` lets `look_up_order` (and `returnable_items` with an order number) give any customer's order: only to see the leak. Never in a real shop |
| `JOIN_TOOLS` | `on` | `off` gives video 18's two tools (no `my_orders`, no `returnable_items`) |
| `TODAY` | the computer's date | The date `returnable_items` counts the days from, also put in the prompt (`Today's date: …`). Set it (`TODAY=2026-12-29`) to repeat a test on another day with the same answers |
| `CACHE_PERSONAL` | `skip` | `skip`: a question about the customer's own things ("my …", "I bought …") is never answered from the cache or kept in it. `off` is video 18's cache: only to see the leak |
| `GRAPH` | `off` | `on` also puts facts from the knowledge graph (`graph.py`) in the prompt, marked `[G]` (to compare; see Results) |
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
Today: 2026-12-29 (the computer's date) · joined lookups: on · knowledge graph: off · personal questions in the cache: skip
Tools: on (look_up_order, search_help, my_orders, returnable_items) · search: always · max steps: 4 · order access: on · tool check: on
Least privilege: reads the index and the order system only (no writes) · tools: look_up_order, my_orders, returnable_items (read-only, the signed-in customer's own orders), search_help · it can't change an order, a refund or a page
Traces: …/19-join-the-dots/traces/traces.jsonl (0 kept) · feedback: …/19-join-the-dots/traces/feedback.jsonl · /traces, /health
Ready in 3.4 s
Open http://localhost:8200
```

Every question prints a `search question:` line, a `user: … · access filter: …` line, a `retrieved:` line with the five chunks and their re-ranker scores, and a `usage:` line with the tokens. Type `a-patel` in **Signed in as** (top right), ask *Where will my parcel be left?*, then do the same as `b-okafor` and as `guest`. Each gets only their own note. Ask *Do you recycle old shoes?* and look at the `Sources:` line under the reply; open the page it names and find the sentence. To compare, start it again with `CITATIONS=off` and ask the same question. With Claude, the start log says `Answer model: claude-haiku-5-5 · citations: on · temperature: not sent`.

Now the order system: as `a-patel`, ask *Has order 1042 been sent yet?* The log shows `step 1 … 1 tool call(s)`, `tool call: look_up_order({"order_id": "1042"})`, `tool result: look_up_order · ok · …` and `step 2`. Ask the same as `b-okafor`: `tool result: look_up_order · refused: order number 1042 is another customer's`. As `guest`: `refused: guest (not signed in)`.

Then the joined lookups: as `a-patel`, ask *Which shoes in my last order can I still return?* No order number is needed. The log shows `tool call: my_orders({})`, `tool call: returnable_items({})` and its line `tool result: returnable_items · ok · today 2026-12-29 · 1042 Trail Runner: not delivered (shipped, expected 2026-12-30): the 14 days haven't started · 1103 Harbour Boot: delivered 2026-12-15 + 14 days = last day 2026-12-29: day 14 of 14, returnable if not worn (today is the last day) · rules: returns-and-refunds.html: 'You can return shoes within 14 days of delivery, and only if they have not been worn.'` (on another day the dates and days change; `TODAY=2026-12-29` gives these). The cache line says `cache: skipped · a personal question ('my')`. To see the knowledge graph's facts for a question without the app: `python graph.py a-patel "Which shoes in my last order can I still return?"`.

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
```

To score the answers while the app runs (another terminal):

```
python eval_live.py --follow                 # every new answer, as it is written; Ctrl+C to stop
python eval_live.py --sample 0.5 --judge 0.1 # half the answers; one in ten also judged by the model (one model call each)
```

For every answer it prints which checks failed and the share right over the last 20 known questions. It only knows the right answer for questions in `tests17.json` (sent with their test id, or the same words with no earlier turns), so mix some test questions into real traffic. It writes `traces/eval_live.jsonl`, and `traces/alerts.jsonl` when the share right drops more than 0.15 below the first 20.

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
| `cache: skipped · a personal question ('my')` | A question about the customer's own things is one customer's answer | Normal: it is never answered from the cache or kept in it |
| A return answer gives the wrong day count | `TODAY` (or the computer's clock) is not today | Check the `Today:` line at start and `today …` in the `tool result: returnable_items` line |
| `rule for shoes: '…' is not in returns-and-refunds.md` when you run `orders.py` | A return rule in `orders.py` no longer matches the words of the page it cites | Copy the rule from the page again (run `ingest.py` first if the page changed) |
| `not read: … a picture` or `a PDF with no text in it (a scan?)` when you run `ingest.py` | The pipeline keeps only text: pictures and scans are skipped | Normal in this video: what is in them can't be found. Reading them is video 20 |
| `returnable_items … no return rule for socks` | The shop's pages have no return rule for that kind of item | Normal: the tool says so instead of guessing; add a rule to `orders.py` only if a page states one |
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

Entity, relation, knowledge graph, GraphRAG. See [Glossary.md](Glossary.md).

Next: the adult size guide's chart is a picture and A. Patel's receipt is a scan. Asked *What UK size is an EU 42?* or *Which card does my scanned receipt for order 1103 show?*, the assistant says "I don't know. Please contact the shop to ask.": nothing in them was ever read.
