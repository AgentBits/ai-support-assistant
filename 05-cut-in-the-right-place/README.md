# 5. Cut in the right place

## The problem

A customer asked: *Can I return a gift card?* Video 4's app answered:

> I don't know. Please contact the shop to ask.

Our support team replied: no, gift cards can't be returned. It's in our terms of sale. And the terms were in the assistant's prompt: the app had retrieved `terms-of-sale.pdf` and `gift-cards.html`.

The answer is one sentence, *"Gift cards cannot be returned."*, in section 5 of a 664-word document with nine sections (orders, payment, delivery, returns, gift cards, your data…). The model had it in front of it, buried in everything else. And because the terms mention almost everything, they were retrieved for 6 of video 4's 12 questions.

The shop and the customer are made up. The replies are real, from Llama 3.2 (3B) on our computer.

## The fix

Cut each document into smaller pieces, **chunks**, and search the chunks instead of whole documents.

**Where to cut** (the chunking strategy):

| Option | What it means | Why we did or didn't pick it |
|---|---|---|
| Every N words | Fixed-size pieces | Simple, but it cuts through topics and sentences |
| At the headings | One chunk per section | Keeps topics together, but sections vary: section 5 of the terms still mixes returns, refunds, sale items and gift cards |
| **Headings, then size, with overlap** (picked) | Cut at headings first; cut any long part into pieces of `CHUNK_SIZE` words; each piece starts `CHUNK_OVERLAP` words before the last one ended | Topics stay together, no chunk is too long, and a cut doesn't lose what came just before it |

Ready-made splitters do the same in libraries such as [LangChain](https://docs.langchain.com/oss/python/integrations/splitters/index) (text splitters) and [LlamaIndex](https://developers.llamaindex.ai/python/framework/module_guides/loading/node_parsers/modules/) (node parsers). Ours is 22 lines (`chunk()` in `app.py`), so every cut can be seen.

**Outcome** for the gift card, with the defaults (80 words, 20 overlap, 5 chunks):

> No, gift cards cannot be returned.

`retrieved: source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 2, source/site/gift-cards.html, source/site/returns-and-refunds.html · Refunds, source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1, source/site/exchanges-and-sizes.html`

The prompt was 587 tokens (video 4: 1076).

**Why these settings.** Same 13 questions for each; ✓ = says what our help pages and terms say, a partial answer is ✗, and "I don't know" counts only when the documents don't cover the question:

| Setting | Score | Median prompt (tokens) |
|---|---|---|
| Video 4: two whole documents | 10 / 13 | 786 |
| Whole sections, 5 chunks | 9 / 13 | 711 |
| 150 words, 30 overlap, 5 chunks | 9 / 13 | 711 |
| **80 words, 20 overlap, 5 chunks** (default) | 11 / 13 | 606 |
| 80 words, no overlap, 5 chunks | 8 / 13 | 596 |
| 40 words, 10 overlap, 5 chunks | 8 / 13 | 459 |
| 80 words, 20 overlap, 2 chunks | 9 / 13 | 384 |
| 80 words, 20 overlap, 3 chunks | 9 / 13 | 435 |
| Whole sections, 3 chunks | 9 / 13 | 499 |
| 80 words, no overlap, 3 chunks | 8 / 13 | 448 |
| 40 words, 10 overlap, 3 chunks | 7 / 13 | 372 |

Most settings did *worse* than whole documents. Chunking only helps when you test your settings on your own questions. These results are from one run each, on our 13 questions, with Llama 3.2 3B. **We picked the default on these same 13 questions, so 11 is its best case.** It beats whole documents by one question, which is close to the noise video 4 showed (one question flipped between versions). The real test is questions it hasn't seen, in video 12. The gift card result has a clear cause you can check (rank 11 → rank 1, below).

**What overlap did:** with 80 words and no overlap, section 5 is cut mid-sentence ("…within 5 working | days of approval…"). The piece with the gift card sentence then shares only "gift" with the question and ranks 11th, so it never reaches the prompt. With 20 words of overlap, the same piece also carries the end of the sentences before it ("every return and approves every refund. Refunds go back to the card or account you paid with…"), shares "return", "gift" and "card", and ranks 1st. At 40 words, the gift card sentence lands in a 16-word piece (plus its title) that shares only "gift" (rank 15).

**All 13 questions:**

| Question | Video 4, whole documents: **10 / 13** | Chunks, 80 / 20 / 5: **11 / 13** |
|---|---|---|
| How long does delivery take? | ✓ Orders leave our warehouse within 2 working days. Delivery takes 2 to 4 working days after that. | ✓ Orders leave our warehouse within 2 working days. Delivery takes 2 to 4 working days after that. |
| How long do I have to return them? (video 1's question) | ✓ You can return shoes within 14 days of delivery, and only if they have not been worn. | ✓ You can return shoes within 14 days of delivery, and only if they have not been worn. |
| Can I return shoes I wore once? | ✓ No, you can only return shoes that have not been worn. | ✓ No, you can only return shoes that have not been worn. |
| Do you sell gift cards? | ✓ Yes, we sell gift cards, which are sold online and sent by email, in amounts from 20 to 200. | ✓ Yes, we sell gift cards online, sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. | ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Where is my parcel? | ✗ If your order has not arrived 7 working days after the tracking email, contact us and we will look into it. | ✗ I don't know. Please contact the shop to ask. |
| How long does delivery to Canada take? | ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. | ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. |
| How much is delivery to the United States? | ✓ Delivery to the United States costs 15. | ✓ Delivery to the United States costs 15. |
| What happens if my parcel is lost? | ✓ If a parcel is lost, we will send a replacement or refund you in full. | ✓ If a parcel is lost, we will send a replacement or refund you in full. |
| Do you offer free delivery? | ✗ I don't know. Please contact the shop to ask. | ✗ I don't know. Please contact the shop to ask. |
| How do I manage my cookie settings? | ✓ I don't know. Please contact the shop. | ✓ I don't know. Please contact the shop. |
| Can I return a gift card? | ✗ I don't know. Please contact the shop to ask. | ✓ No, gift cards cannot be returned. |
| Can I send them back? | ✓ Yes, you can return shoes within 14 days of delivery, and only if they have not been worn. | ✓ Yes, you can return shoes within 14 days of delivery, and only if they have not been worn. |

**What still goes wrong:**

- **Where is my parcel?** It retrieved the delivery section of the terms, not the order-tracking page. That page says "track your order"; it never says "parcel". Word matching can't tell that they mean the same thing here. Video 6 searches by meaning.
- **Do you offer free delivery?** The chunk that says delivery "costs 4, whatever the size of the order" was in the prompt (4th of 5), and the model still said "I don't know". For this question, with this model, it didn't connect "costs 4" with "free".

## How it works: four ways to cut the same document

`demo_chunk.py` cuts the terms of sale every way the video draws, with `app.py`'s own `chunk()`, `words()` and scoring, and shows where the answer to "Can I return a gift card?" lands. Plain Python, no model needed.

```
python3 demo_chunk.py
"Can I return a gift card?" · the answer: "Gift cards cannot be returned."

fixed size, 80 words                          terms:  9 chunks,  7 end mid-sentence · answer chunk ranks   4 (shares gift, return)
by heading                                    terms:  9 chunks,  0 end mid-sentence · answer chunk ranks   1 (shares card, gift, return)
ours: headings, then 80 words, 20 overlap     terms: 13 chunks,  3 end mid-sentence · answer chunk ranks   1 (shares card, gift, return)
by sentence, up to 80 words                   terms:  9 chunks,  0 end mid-sentence · answer chunk ranks   3 (shares card, gift)
ours, no overlap                              terms: 13 chunks,  3 end mid-sentence · answer chunk ranks  11 (shares gift)
ours, 40 words                                terms: 23 chunks, 13 end mid-sentence · answer chunk ranks  15 (shares gift)
ours, 150 words                               terms:  9 chunks,  0 end mid-sentence · answer chunk ranks   1 (shares card, gift, return)
```

- **Every 80 words** is simple, but 7 of its 8 cuts land inside a sentence.
- **By heading** cuts no sentence, but section 5 becomes one 106-word chunk that mixes returns, refunds, sale items and gift cards.
- **By sentence** keeps sentences whole, but the answer's chunk loses the word "return" and ranks 3rd.
- **Ours** (headings, then 80-word pieces with 20 words of overlap) puts the answer first, in a 46-word chunk. Without the overlap that chunk ranks 11th; with 40-word pieces, 15th.
- **Parent and child chunks** (search small chunks, hand the model the whole section) and **semantic chunking** (cut where the meaning changes, which needs video 6's meaning search) are not used in this series.

Ready-made splitters: LangChain's [`RecursiveCharacterTextSplitter` and `CharacterTextSplitter`](https://docs.langchain.com/oss/python/integrations/splitters/index); LlamaIndex's [`SentenceSplitter`, `MarkdownNodeParser`, `HierarchicalNodeParser` (parent and child) and `SemanticSplitterNodeParser`](https://developers.llamaindex.ai/python/framework/module_guides/loading/node_parsers/modules/). Ours is `chunk()` in `app.py`: 22 lines.

## What changed in this folder

- `ingest.py`: headings are kept. A web page's `<h2>`/`<h3>` and a PDF line like "5. Returns and refunds" are written with `## ` in front, so a chunk can start there. Run it again to rebuild `docs/`. `ingest.py` now reports the terms as 673 words: the nine `##` marks count as words.
- `app.py`: new `chunk()`, which cuts each document at its `##` headings, then by size with overlap, and starts every chunk with its document's title and heading. `CHUNKS` replaces `PAGES`; `retrieve()` scores chunks. The terminal shows chunk names, for example `terms-of-sale.pdf · 5. Returns and refunds · part 2`.
- Settings: `TOP_PAGES` is replaced by `TOP_CHUNKS`; `CHUNK_SIZE` and `CHUNK_OVERLAP` are new.
- `demo_chunk.py` (new): cuts the terms of sale four ways and ranks the answer (see "How it works").
- `Glossary.md`: four new words.

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With 4–8 GB, use the smaller model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. A 4 GB Linux test box ran the 3B model without running out of memory, but left little room for anything else |
| **Free disk space** | About 3 GB on macOS · about 6 GB on Windows · Linux: model plus Ollama | The model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). We didn't measure a native Linux install |
| **Software** | [Ollama](https://ollama.com) and Python 3.10 or newer | One Python package, `pypdf` (BSD licence), in its own virtual environment: about 18 MB |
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
cd ai-support-assistant/05-cut-in-the-right-place
ollama pull llama3.2
```

### Make a virtual environment and install pypdf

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
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | The model runs somewhere else: another computer's Ollama or a provider's address (note the `/v1`) |
| `LLM_MODEL` | `llama3.2` | Replies are slow or memory is short: `llama3.2:1b`, or another model your service offers |
| `LLM_API_KEY` | empty | Only for a provider that needs a key (video 11). Ollama doesn't |
| `PORT` | `8200` | Something else is using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2) |

How to set one:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `CHUNK_SIZE=40 python app.py` | `$env:CHUNK_SIZE="40"; python app.py` |

### Build and run

```
python ingest.py
python app.py
```

Open http://localhost:8200 and ask *Can I return a gift card?* The terminal shows the five chunks it retrieved. Then try `CHUNK_OVERLAP=0` and ask again: the gift card chunk drops out.

Your replies may differ by a word or two on another computer or another Ollama version.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `ValueError: range() arg 3 must not be zero`, or long sections missing from the terminal's chunk names | `CHUNK_OVERLAP` is equal to or bigger than `CHUNK_SIZE` | Keep the overlap smaller than the size, for example a quarter of it |
| Chunks have no headings in their names | `docs/` was made by video 4's `ingest.py`, without `##` lines | Run this folder's `python ingest.py` again |
| A new document is one big chunk per section | Its sections are shorter than `CHUNK_SIZE`, or it has no headings | Normal. Without headings it is cut by size only |
| Answers changed after you changed a setting | Different chunks reach the prompt | Normal. Compare on the same questions, as in the table above |
| Everything from video 4 (venv, pypdf, `ingest.py`) | | See [video 4's troubleshooting](../04-messy-documents/README.md#troubleshooting) |

## New words

Chunk, chunk size, overlap, chunking strategy. See [Glossary.md](Glossary.md).

Next: finding text by meaning.
