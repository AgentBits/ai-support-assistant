# 11. Only from the source

## The problem

At the end of video 10, a customer asked *Do you recycle old shoes?* Search found the recycling page and put both its parts first and second in the prompt. Video 10's app answered:

> At Blue Kite Shoes, we invite you to recycle your old shoes with us, but we don't have a specific recycling program in place.

The page says the opposite: *"We've partnered with a local recycling service that will transform your old shoes into new products."* (Its second part says to check whether your local council has a shoe recycling program; that's the council's, not ours.) Video 10's prompt already said *"Answer only from the shop rules and the help pages below"* and *"Never add facts that are not in them"*. The model didn't follow it, and the pages went in one after another without names, so nobody could check which sentence a reply came from.

Going through every reply in our tests, we found three kinds of made-up answers (hallucinations):

| Kind | Question | Reply | What the pages say |
|---|---|---|---|
| Says the opposite | Do you recycle old shoes? | *"... we don't have a specific recycling program in place."* | *"We've partnered with a local recycling service ..."* |
| Adds a detail | Do you offer free delivery? | *"No, delivery costs £4, whatever the size of the order."* | *"costs 4"*: no currency anywhere |
| Invents a thing | How do I manage my cookie settings? | *"... clicking on the "Cookie Settings" link at the bottom of the page ..."* | No page mentions such a link |

One more fault was in the prompt itself: `examples.md`, sent since video 2, teaches *"Do you ship to Canada? → I don't know"*, but `international-delivery.html` gives Canada's delivery time and price. Asked *Do you ship to Canada?*, video 10's prompt answered *"I don't know. Please contact the shop to ask."*

## The fix

**Number the pages, ask for the numbers back, and show them (citations).** With `CITATIONS=on` (the default) the prompt is:

- `answer.md` (new): answer only from the numbered pages and the shop rules; state a rule completely, with all its conditions; every fact must be written in a page you use; write the page numbers in square brackets, like `[2]` or `[1][3]`, and `[R]` for the shop rules; if the pages and rules don't answer it, reply exactly *"I don't know. Please contact the shop to ask."*; two examples (socks → I don't know; a refund, with `[R]`). The misleading Canada example is gone.
- the five chunks, each as `[n] page name` and its text;
- `[R] Shop rules:` and `rules.md`.

The app then turns the numbers into a line under the reply:

```
No, you can return shoes only if they have not been worn. [1][2]

Sources: [1] source/site/returns-and-refunds.html · Returning shoes · [2] source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1
```

`CITATIONS=off` gives video 10's prompt, unchanged (38 of 39 test replies came out identical to video 10).

**Switch the answer model to a paid one: Claude Haiku 5.5.** With the same prompt, the laptop model still made things up and cited pages that don't hold the answer. Claude Haiku 5.5 (`claude-haiku-5-5`) was right more often in every group. The app calls it through Anthropic's OpenAI-compatible endpoint, so the code that calls the model is the same as for Ollama: only settings change (see Settings). Embeddings and the re-ranker stay on your computer. Providers' own SDKs offer more (for example native citations and prompt caching); this series keeps one simple way to call any model.

**Results** (same tests as video 10: 19 questions, 15 two-message follow-up chats, 5 longer chats; one run each, on a Mac Studio; every reply judged by hand, with its reason, in the series' review files):

| Setting | Right: questions | Right: follow-ups | Right: longer chats | Made up | Citation holds the answer | Median reply | Cost of the whole test |
|---|---|---|---|---|---|---|---|
| `llama3.2`, video 10's prompt (`CITATIONS=off`) | 13/19 | 10/15 | 4/5 | not judged (seen: the recycling reply) | — | 0.31 s | $0 |
| `llama3.2`, citations | 13/19 | 11/15 | 4/5 | 2 ("£4"; the cookie link) | 22/30 | 0.37 s | $0 |
| Claude Haiku 5.5, citations | 19/19 | 13/15 | 5/5 | 2 (false "corrections", below) | 32/34 | 1.45 s | $0.0135 (calculated) |

"Right" and "made up" are separate: a reply can be right and still add something no page says ("£4"), or say only what a page says and still leave out a condition. Cost is calculated from the token counts the API returned (82,932 in, 10,477 out over 89 calls, including the follow-up rewrite calls) and the published price, $0.10 in and $0.50 out per million tokens (opened 2026-12-28).

**Haiku's own failure.** In two longer chats, Haiku added a "correction" of its own earlier, true answer: after answering about the student discount (with the code, cited), two questions later it said *"the help pages don't mention a student discount or a code 'STUDENT10'"*. They do; but in that turn search had found pages about a boot, so it judged its earlier answer against the wrong pages. Video 12 measures this.

**I don't know, when it should, and when it shouldn't.** *Do you sell socks?* (no page): all three settings answered *I don't know*. *How do I manage my cookie settings?* (no page): video 10's prompt and Haiku said *I don't know*; `llama3.2` with citations made up a link. *Do you have a shop in Paris?*: the terms answer it (*"Blue Kite Shoes is an online shop: we have no physical stores."*, 5th in the prompt), yet all three said *I don't know*: a wrong abstain. *What is your phone number?* (the contact page): all three answered it. *Do you ship to Canada?*: video 10's prompt said *I don't know*; with citations, both models answered *"Yes, we deliver to Canada"* with the delivery page cited.

## What changed in this folder

- `answer.md` (new): the answer prompt with citations and the exact *I don't know* sentence.
- `app.py`:
  - `CITATIONS` (new, default `on`): `prompt_for()` numbers the pages and marks the rules `[R]`; with `off` it builds video 10's prompt;
  - `sources()` (new): turns `[n]` and `[R]` in a reply into the `Sources:` line, added after the reply;
  - `TEMPERATURE`: now sent only when it isn't empty. Claude Haiku 5.5 rejects it (HTTP 400, *"`temperature` is deprecated for this model."*, seen 2026-12-28), so for the paid model set `TEMPERATURE=` (empty). The laptop model still gets 0;
  - each model call asks for its token counts and prints a `usage:` line (`usage: 955 prompt tokens, 37 reply tokens · claude-haiku-5-5`); the follow-up rewrite call is marked `(short call)`;
  - the start log prints the answer model, citations and temperature.
- `demo_ask.py` from video 10 isn't copied; it's in `10-ask-it-better`.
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
cd ai-support-assistant/11-only-from-the-source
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
| `HTTP Error 404: Not Found` on the first question, with Claude | The embeddings followed `LLM_BASE_URL` to Anthropic, which has no embedding model | Set `EMBED_BASE_URL=http://127.0.0.1:11434/v1` and `EMBED_API_KEY=` (empty), so embeddings stay on Ollama |
| HTTP 400, *"`temperature` is deprecated for this model."* | Claude Haiku 5.5 rejects `temperature` | Set `TEMPERATURE=` (empty) |
| HTTP 401 | The key is missing or wrong | Check `LLM_API_KEY` |
| No `Sources:` line | `CITATIONS=off`, or the reply has no `[n]` (an *I don't know* usually has none) | Normal for *I don't know*; otherwise check `CITATIONS` |
| A `Sources:` line that doesn't hold the answer | The model cited a page that's near the topic but doesn't say it (it happened with the laptop model 8 times in 30) | Open the page and check; a stronger model cites better (Haiku: 2 in 34) |
| Claude "corrects" an earlier true answer | That earlier page wasn't among this turn's chunks | Known; video 12 measures it |
| Everything from video 10 (rewriting, re-ranker, memory) | | See [video 10's troubleshooting](../10-ask-it-better/README.md#troubleshooting) |

## New words

Hallucination, faithful, citation, abstaining. See [Glossary.md](Glossary.md).

Next: is it actually better? We stop guessing and measure.
