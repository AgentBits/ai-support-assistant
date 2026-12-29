# 10. Ask it better

## The problem

At the end of video 9, a customer asked *Do you sell gift cards?* (*Yes, …*) and then *Can I return one?* Video 9's app answered:

> I don't know. Please contact the shop to ask.

The answer is in our terms: *"Gift cards cannot be returned."* The chat page sends the model the whole chat, so the model knows what "one" is. But search only got the last message, *Can I return one?*, and found chunks about returning shoes. The chunk with the answer was 5th in search, and the re-ranker dropped it.

The same happened with *How much is the BK-2230?* → *Is it waterproof?*: search got *Is it waterproof?*, found the waterproofing page and other shoe rows, and never the Ridge Boot's row in the product list. Of 7 follow-up chats, video 9's app got 1 right.

## The fix

**Rewrite the follow-up before searching.** One extra call to the same chat model, with a short prompt (`rewrite.md`) and the chat so far, turns the last message into a question that stands on its own. Search then uses that question; the model still answers from the whole chat, as before.

| The customer asks | Search gets now |
|---|---|
| Can I return one? (after gift cards) | Can I return a gift card? |
| Is it waterproof? (after the BK-2230) | Is the Ridge Boot with product code BK-2230 waterproof? |
| What sizes does it come in? (after the Trail Runner) | What sizes does the Trail Runner shoe come in? |
| How long does it take? (after delivery to the United States) | How long does delivery to the United States take? |
| How long are they valid? (after gift cards) | How long are the gift cards valid for? |
| How long does that take? (after getting money back) | How long does the refund process take? |
| And to Canada? (after delivery) | And to Canada? (left as it was) |

`llama3.2` at temperature 0 on a Mac Studio, one run each. With *Can I return a gift card?*, the chunk *"Gift cards cannot be returned."* is 1st in search and 1st in the prompt, and the reply is *"No, gift cards cannot be returned."*

**The rewrite prompt needs an example.** Our first prompt had no example, and the 3B model answered with notes about the question instead of a question, for example *"This question is about the return policy of gift cards purchased from Blue Kite Shoes. Customer: Can I return one?"* With one example in the prompt (a made-up chat about insoles, true to our insoles page) it returned just the question for 6 of the 7 chats (`rewrite.md`).

**Options considered:**

| Option | What it is | Here |
|---|---|---|
| Rewrite with the chat (query rewriting) | The chat model turns the follow-up into a question that stands on its own | Tested, **picked** (`REWRITE=chat`) |
| Search the whole chat | Glue all the messages together and search with that; no extra model call | Tested (`REWRITE=whole`): as good on two-message chats, worse on longer ones |
| Other phrasings (multi-query) | The chat model writes other ways to ask; each is searched, the lists are merged by rank (reciprocal rank fusion, video 8) | Tested (`QUERIES=3`) |
| A made-up answer (HyDE, Hypothetical Document Embeddings) | The chat model writes an answer without the pages; that text is searched by meaning, because it's written like a help page | Tested (`HYDE=on`) |
| Step-back question | Ask a more general question first ("what is the returns policy?") | Not tested |
| Split into smaller questions | One search per part of a question with several parts | Not tested |

**Outcome.** 19 questions asked on their own, and 7 follow-up chats (the first question, the app's reply, then the follow-up), hybrid search with the bge re-ranker, `llama3.2` at temperature 0 on a Mac Studio, one run each. ✓ = the right answer with every condition, scored as in every video; "I don't know" is right only when the pages don't answer.

| Setting | 19 questions | 7 follow-ups | Answer chunk in the prompt (follow-ups) | Median time, follow-up |
|---|---|---|---|---|
| `REWRITE=none` (video 9) | 13 / 19 | 1 / 7 | 2 / 7 | 0.25 s |
| **`REWRITE=chat`** (default) | **13 / 19** | **5 / 7** | **7 / 7** | 0.40 s |
| `REWRITE=chat`, `QUERIES=3` | 12 / 19 | 5 / 7 | 6 / 7 | 0.59 s |
| `REWRITE=chat`, `HYDE=on` | 12 / 19 | 5 / 7 | 6 / 7 | 0.71 s |
| `REWRITE=whole` | 13 / 19 (unchanged: one message is the whole chat) | 5 / 7 | 7 / 7 | |

**Longer chats.** In the chats above, the follow-up comes right after its topic. In 5 longer chats, the topic changes first (for example *Do you sell gift cards?*, then *Is the Trail Runner waterproof?*, then *What sizes does it come in?*):

| | Right | Answer chunk in the prompt | … and first |
|---|---|---|---|
| `REWRITE=none` | 0 / 5 | 0 / 5 | 0 / 5 |
| `REWRITE=chat` | 4 / 5 | 4 / 5 | 3 / 5 |
| `REWRITE=whole` | 3 / 5 | 3 / 5 | 1 / 5 |

With the whole chat, the earlier topic comes back: for *What sizes does it come in?*, the two gift card chunks were 1st and 2nd and the product list 3rd. For *How long does it take?* (after payment methods, then delivery to the United States), the payment chunks filled the top and the country table wasn't in the prompt. Rewriting missed one too: after *How long does delivery take?* and *Do you sell gift cards?*, it left *Can I return one?* as it was.

Rewriting changes nothing for a question asked on its own, and took follow-ups from 1 to 5 right. Other phrasings and the made-up answer added nothing here, and each lost *How do I get my money back?* (the reply explained how to start a return instead). They also change the search for every question, not only follow-ups, so the first reply in a chat can change too. We picked the default on the same questions, so it's a best case; the real test is new questions (video 12).

The two follow-ups still wrong with rewriting:

- *And to Canada?* was left as it was by the rewrite, and the reply was *I don't know*, even though the country table was 1st in the prompt. Asked on its own, *How long does delivery to Canada take?* is answered right (5 to 8 working days). We didn't measure why the model said it didn't know.
- *How long does that take?* (after *How do I get my money back?*) was rewritten well, *How long does the refund process take?*, and the Refunds chunk was 1st in the prompt, but the reply was *I don't know*. The answer was in the prompt and not used.

**8 new follow-up chats** (other pages, after the settings were picked):

| | Right | Answer chunk in the prompt |
|---|---|---|
| `REWRITE=none` | 4 / 8 | 2 / 5 |
| `REWRITE=chat` | 5 / 8 | 5 / 5 |
| `REWRITE=whole` | 5 / 8 | 5 / 5 |

Three of the 8 have no answer in our pages (warehouse opening hours, which shoes are vegan, a reward for recycling); "I don't know" is right for those, with or without rewriting. With rewriting, the answer chunk was in the prompt for all 5 that have one. What's left is the model: *What if it has already left?* (after changing an order) got *I don't know* with the orders chunk 1st; the student discount reply gave the code but left out the proof of student status; the repair price reply said *I don't know* where the page says the shop sends a quote.

And one first reply, not a follow-up: *Do you recycle old shoes?* → *"we invite you to recycle your old shoes with us, but we don't have a specific recycling program in place."* Both recycling chunks were 1st and 2nd in the prompt, and the page says *"We've partnered with a local recycling service"*. The right chunks came back, and the answer said something they don't. That's video 11.

## How it works: inside asking better

`demo_ask.py` uses the app's own functions and prompts. For the gift card chat (`demo_ask.py --answer "terms-of-sale.pdf · 5. Returns and refunds · part 2"`):

| Searched with | Where the answer chunk is |
|---|---|
| *Can I return one?* (the last message) | 5th in search; the re-ranker then drops it from the 5 |
| *Can I return a gift card?* (rewritten) | 1st |
| 3 phrasings, merged by rank | 1st |
| The question, by meaning only | 2nd (cosine similarity 0.689) |
| The made-up answer, by meaning only | 10th (0.653) |

The made-up answer was *"Unfortunately, gift cards are non-refundable and non-exchangeable at Blue Kite Shoes. However, if the gift card is defective or has an error, please contact our customer service team …"*. Its invented part about defects pulled meaning search toward the warranty page (1st, 0.745) and the repairs page. For the Trail Runner sizes chat, the made-up answer said *"sizes 6-12 for men and 5-11 for women"* (our list says 35 to 42) and put the answer chunk 8th by meaning, against 6th for the question. A made-up answer is only used to search, never shown; for our questions, its invented details pulled search the wrong way. HyDE was described by Gao and others in 2022 ("Precise Zero-Shot Dense Retrieval without Relevance Labels"), for searching without training data.

## What changed in this folder

- `app.py`:
  - three new settings: `REWRITE`, `QUERIES`, `HYDE`;
  - `ask_model()`: one short call to the chat model, without streaming;
  - `search_question()`: the question search should use (the rewritten follow-up with `REWRITE=chat`);
  - `search_texts()` and `merge()`: other phrasings and the made-up answer, each searched, merged by rank (reciprocal rank fusion);
  - `retrieve()` searches every text and merges the lists before the re-ranker; the re-ranker scores each chunk against the (rewritten) question;
  - `prompt_for()` now gets the whole chat, and prints `search question:` (and `also searched:` for phrasings and the made-up answer);
  - the start log prints the three settings.
- `rewrite.md`, `phrasings.md`, `hyde.md` (new): the three prompts.
- `demo_ask.py` (new): see "How it works". `demo_rerank.py` and `scale_test.py` from video 9 aren't copied; they're in `09-best-first`.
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
| **Internet** | Only for the downloads, including the re-ranker on the first start | After that, everything runs on your computer |

Measured on a Mac and in a small Linux container (2 CPUs, 4 GB). **Windows has not been tested by us yet**; its numbers come from Ollama's documentation.

**This folder has been tested on macOS only so far** (Python 3.12, sentence-transformers 6.3.0). It needs nothing new to install: the same packages and models as video 9. It uses nothing specific to one system, but PyTorch is a big download; check [pytorch.org](https://pytorch.org/get-started/locally/) if pip can't find a version for your computer.

**How fast to expect:** a follow-up now makes one extra short call to the chat model before searching. On a Mac Studio (M5 Max) the median follow-up took 0.40 s against 0.25 s without rewriting (7 chats, one run each). For video 9's numbers: after the first question, a reply took about 0.4 s on an Apple M1 Pro laptop, and 5–15 s on the small 2-CPU Linux box (with the thread fix in Troubleshooting). The first question after starting is slower, because the model is loading: about 1.5 s on the Mac, about 26 s on the Linux box.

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
cd ai-support-assistant/10-ask-it-better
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
| `LLM_API_KEY` | empty | Only for a provider that needs a key (video 11). Ollama doesn't |
| `PORT` | `8200` | Something else is using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2) |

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
Open http://localhost:8200
```

Every question prints a `search question:` line (the rewritten question for a follow-up, the question itself otherwise) and a `retrieved:` line with the five chunks and their re-ranker scores. Ask *Do you sell gift cards?*, then *Can I return one?*, and watch the `search question:` line. To compare, start it again with `REWRITE=none` and ask the same two questions.

To look inside without the chat page:

```
python demo_ask.py
python demo_ask.py "Is the Trail Runner waterproof?" "What sizes does it come in?" --answer "our-shoes.html · part 1"
```

It prints what search finds for the last message alone, the rewritten question and what it finds, three phrasings merged, and the made-up answer with its closest chunks by meaning.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `search question:` shows notes, several lines, or a whole chat instead of one question | The small model didn't follow `rewrite.md` (it happened with our first prompt, which had no example) | Keep the example in `rewrite.md`, or add one closer to your own shop; a bigger chat model follows it better |
| `search question:` is the follow-up unchanged (for example *And to Canada?*) | The model didn't see anything to fill in | Ask the follow-up as a full question, or try another example in `rewrite.md` |
| Replies to follow-ups are slower | Each follow-up makes one more model call before searching; `QUERIES` and `HYDE` add more | Normal. `REWRITE=none` skips it |
| A different first reply with `QUERIES` or `HYDE` | Both change the search for every question, not only follow-ups | Normal; that's why they're off by default |
| Everything from video 9 (re-ranker downloads, memory) | | See [video 9's troubleshooting](../09-best-first/README.md#troubleshooting) |

## New words

Conversation memory, query rewriting, multi-query, HyDE. See [Glossary.md](Glossary.md).

Next: only from the source.
