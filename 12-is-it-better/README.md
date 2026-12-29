# 12. Is it better?

## The problem

Every video changed something: the prompt, the chunks, search, the re-ranker, the follow-up question, citations, the model. Each time we judged the replies by hand (video 11: `score11.py`, 39 replies per setting, each with a reason). That doesn't scale, and it misses things: in video 10, other phrasings broke *How do I get my money back?*, and we only saw it because that question happened to be in our list. In video 11, the hand grading called *Do you have a shop in Paris?* unanswered, though the terms answer it.

## The fix: a test set, two retrieval scores, and a judge model

**A test set** (`tests12.json`, 50 items) holds questions with their right answers, written from the pages before anything runs. Each item has:

- the question, and for chats the earlier turns (the assistant's are fixed true answers, so every model gets the same chat);
- the right answer, the conditions it must keep (`must_keep`), and the exact sentence(s) on the page it comes from (`evidence`, page + quote, so a re-chunk doesn't break it);
- a kind: single 13, follow-up 12, contradiction 6 (pages that disagree), condition 5, code 5 (product codes, with near-miss codes), longer 5, dont-know 4 (no page answers; every one searched against all 83 chunks).

39 of the items are video 11's tests, unchanged.

**Retrieval scores** (`score_retrieval.py`): for each test it asks the app's own `search_question()` and `retrieve()` for the five chunks that go into the prompt, and finds where the right chunk is.

- *recall@k* (found in the top k): the share of a test's right sentences found in the first 1, 3 or 5 chunks.
- *MRR* (mean reciprocal rank, the rank score): 1 / the rank of the first right chunk (1st = 1, 2nd = ½, 5th = ⅕, not found = 0), averaged.

**A judge model** (`judge.py`, rules in `judge.md`): Claude Haiku 5.5 grades each reply *right* (the right answer, every condition kept) and *faithful* (nothing the given pages don't say), with a reason, as one line of JSON. It uses the app's own `ask_model()`.

## Results (Mac Studio, 2026-12-28; answer model Claude Haiku 5.5)

| Search | found in top 1 | top 3 | top 5 | rank score (MRR) | product codes first |
|---|---|---|---|---|---|
| re-ranker on (default) | 0.78 | 0.91 | 0.98 | 0.88 | 5 of 5 |
| re-ranker off | 0.65–0.70 | 0.90–0.92 | 0.96 | 0.80–0.83 | 1 of 5 |

46 tests scored (the 4 dont-know items have nothing to find); three runs each, because Haiku's rewritten follow-ups vary a little between runs. With the re-ranker the scores were the same in all three; without it, the right page came first less often and the rank score was always lower (found in the top 3 was about the same). *Where is my parcel?* loses its page completely without it. Contradictions are the weakest kind; in 5 of 6 longer chats the first turn's page is gone by the last turn.

**Answers** (Claude Haiku 5.5, re-ranker on), graded by hand: right 47 of 50, faithful 50 of 50, citation holds the answer 43 of 44. Not right: *Can I return one?* (the reply says "I don't know", then "Wait, let me reconsider", then the right answer), the repair price follow-up ("I don't know"; the repairs page answers it), and *Are all your shoes waterproof?* (leaves out "not fully waterproof").

**The judge against hand grades:** on Haiku's 50 replies it agreed every time (right and faithful). The judge is Haiku too, so it was also run on video 11's llama3.2 replies, already graded by hand: it agreed on 37 of 39 (right) and 39 of 39 (faithful). The two disagreements: one where the judge was stricter and arguably right, and one where the same reply ("I don't know. Please contact the shop to ask.") was graded right for one model and wrong for the other, with different pages shown. Grading 50 replies cost $0.0104 (calculated from the API's token counts). A judge is fast and cheap; check it against a person first, and read the disagreements.

**Re-ranker on or off, answers** (graded by the judge): right 47 vs 45 of 50. Too small to call on 50 questions; the search scores are what support keeping it.

**Haiku "correcting" true earlier answers** (video 11): in video 11's setup (its own earlier replies fed back), 4 times in 18 longer chats, three of them in the same chat (student discount, then a boot). With the test's fixed true earlier turns: 0 in 6. Why is not tested.

This is a small test: with 50 questions, a difference of one or two is not a result.

## What changed in this folder

- `tests12.json` (new): the test set.
- `score_retrieval.py` (new): retrieval scores per kind and overall; `--out` saves every test's chunks and ranks, `--cost` logs model calls and tokens.
- `judge.py`, `judge.md` (new): the judge model and its rules.
- `app.py`: unchanged from video 11. `search.py` from video 11 isn't copied; it's in `11-only-from-the-source`.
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
cd ai-support-assistant/12-is-it-better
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
| `WARNING: no chunk holds any quote of …` | A test's sentence isn't in any chunk (the page changed, or a sentence was split across chunks) | Fix the quote in `tests12.json`, or re-run `ingest.py` and `index.py` |
| Scores move a little between runs | The follow-up rewrite isn't the same every time (temperature isn't sent to Claude) | Run each setting more than once and compare the spread |
| The judge's line isn't JSON | The model added text around it | `judge.py` reads the first `{…}`; if a grade is `null`, read that reply yourself |
| Everything from video 11 (Claude settings, citations) | | See [video 11's troubleshooting](../11-only-from-the-source/README.md#troubleshooting) |

## New words

Test set, ground truth, recall@k, MRR, LLM-as-judge. See [Glossary.md](Glossary.md).

Next: the shop changes its pages. Keeping the index up to date.
