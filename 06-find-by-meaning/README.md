# 6. Find by meaning

## The problem

A customer asked: *Is there a fee to post them back?* Video 5's app answered:

> I don't know. Please contact the shop to ask.

Our returns page says: *"We send a free return label within one working day."* But video 5's app matches words. The question's words (after leaving out little words) are "there", "fee", "post" and "back". The chunk with the answer shares none of them. The first chunk it retrieved, about out-of-stock items, shares two: "there" and "back" ("back in stock").

Same meaning, different words: word matching can't see that.

The shop and the customer are made up. The replies are real, from Llama 3.2 (3B) on our computer.

## The fix

Search by meaning. An **embedding model** turns any text into a **vector**, a list of numbers that stands for its meaning (an **embedding**). Texts that mean similar things get vectors that point in a similar direction; how close two vectors point is their **similarity**. The app embeds every chunk once when it starts, embeds each question, and keeps the 5 most similar chunks (**top k**, `TOP_CHUNKS`).

Real similarities for the fee question, with `nomic-embed-text`:

| Chunk | Similarity |
|---|---|
| returns-and-refunds · How to start a return ("…free return label…") | 0.59 |
| gift-cards | 0.54 |
| out-of-stock-items · part 2 | 0.51 |

**Which embedding model:**

| Model | Where it runs | Size | Numbers per text |
|---|---|---|---|
| [`nomic-embed-text`](https://ollama.com/library/nomic-embed-text) (picked) | Your computer, with Ollama (open source) | 274 MB | 768 |
| [`all-minilm`](https://ollama.com/library/all-minilm) | Your computer, with Ollama (open source) | 45 MB | 384 |
| Others: BGE, mxbai-embed-large | Your computer (open source) | | |
| OpenAI, Google, Cohere, Voyage | A provider, with an API key (video 11 explains keys) | | |

On our 16 questions (video 5's 13, plus three said in different words), 5 chunks each:

| Embedding model | A retrieved chunk held the answer | Right answers |
|---|---|---|
| all-minilm | 13 / 15 | 9 / 16 |
| **nomic-embed-text** (default) | 14 / 15 | 13 / 16 |
| all-minilm, 3 chunks (not in the video) | 11 / 15 | 11 / 16 |

15, not 16: our pages don't answer the cookie question, so there is no chunk to find. The 3-chunk row is for comparison only: `TOP_CHUNKS` stays at 5 from video 5, it found the answer less often (11 of 15), and its better answer count is one run on the same questions. With this model even unrelated texts score about 0.5; only the order matters. Meaning search always returns `TOP_CHUNKS` chunks: unlike word matching, there is no "nothing" (the cookie question gets five chunks scoring 0.44 to 0.47).

**Outcome** for the fee question:

> Within one working day, we send a free return label.

`retrieved: source/site/returns-and-refunds.html · How to start a return (0.59), source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1 (0.56), source/pdf/terms-of-sale.pdf · 4. Delivery · part 2 (0.54), source/site/gift-cards.html (0.54), source/pdf/terms-of-sale.pdf · 6. Faulty shoes (0.54)`

**Word matching vs meaning, all 16 questions** (each cell: answer chunk retrieved / answer right; ✓ = says what our help pages and terms say, partial = ✗):

| Question | Video 5, word matching: chunks 13/15, answers **13 / 16** | Video 6, meaning: chunks 14/15, answers **13 / 16** |
|---|---|---|
| How long does delivery take? | ✓ / ✓ Orders leave our warehouse within 2 working days. Delivery takes 2 to 4 working days after that. | ✓ / ✓ Delivery takes 2 to 4 working days after the order leaves our warehouse. |
| How long do I have to return them? (video 1's question) | ✓ / ✓ You can return shoes within 14 days of delivery, and only if they have not been worn. | ✓ / ✗ You can return shoes within 14 days of delivery. |
| Can I return shoes I wore once? | ✓ / ✓ No, you can only return shoes that have not been worn. | ✓ / ✗ I don't know. Please contact the shop to ask. |
| Do you sell gift cards? | ✓ / ✓ Yes, we sell gift cards online, sent by email, in amounts from 20 to 200. | ✓ / ✓ Yes, we sell gift cards online, sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | ✓ / ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. | ✓ / ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Where is my parcel? | ✗ / ✗ I don't know. Please contact the shop to ask. | ✗ / ✗ I don't know. Please contact the shop to ask. |
| How long does delivery to Canada take? | ✓ / ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. | ✓ / ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. |
| How much is delivery to the United States? | ✓ / ✓ Delivery to the United States costs 15. | ✓ / ✓ Delivery to the United States costs 15. |
| What happens if my parcel is lost? | ✓ / ✓ If a parcel is lost, we will send a replacement or refund you in full. | ✓ / ✓ If a parcel is lost, we will send a replacement or refund you in full. |
| Do you offer free delivery? | ✓ / ✗ I don't know. Please contact the shop to ask. | ✓ / ✓ No, we do not offer free delivery. |
| How do I manage my cookie settings? | – / ✓ I don't know. Please contact the shop. | – / ✓ I don't know. Please contact the shop. |
| Can I return a gift card? | ✓ / ✓ No, gift cards cannot be returned. | ✓ / ✓ No, gift cards cannot be returned. |
| Can I send them back? | ✓ / ✓ Yes, you can return shoes within 14 days of delivery, and only if they have not been worn. | ✓ / ✓ Yes, you can return shoes within 14 days of delivery, and only if they have not been worn. |
| My shoes are too small. Can I swap them for a bigger size? | ✓ / ✓ No, we don't swap shoes directly. Return the pair (see Returns and refunds) and place a new order for the size you need, so you get it as fast as possible. | ✓ / ✓ No, we don't swap shoes directly. Return the pair and place a new order for the size you need, so you get it as fast as possible. |
| Is there a fee to post them back? | ✗ / ✗ I don't know. Please contact the shop to ask. | ✓ / ✓ Within one working day, we send a free return label. |
| How do I get my money back? | ✓ / ✓ Money goes back to your card within 5 working days of approval. | ✓ / ✓ You will receive your refund within 5 working days of approval by a person in our shop. |

**Meaning search finds more. On these 16 questions, it doesn't answer more.** It won the fee question and free delivery. It lost "Can I return shoes I wore once?" (the right chunks were 1st and 2nd; with other chunks around them, the model said "I don't know") and video 1's question (it dropped "not worn"). One run each, on the same questions, so the comparison is close. Questions it hasn't seen come in video 12.

**What still goes wrong:**

- **Where is my parcel?** Meaning search found the order-tracking page, but its second half (`order-tracking · part 2`), without the steps. The answer is still "I don't know".
- **It gets slow.** Comparing one question with our 78 chunks took 6 ms. With 50,000 chunks (copies of our real vectors) it took 3.17 s for every question, in plain Python, the way our app does it, on our laptop (the vectors were made on the Mac Studio). A vectorised library would be far faster; a vector database also keeps the vectors so they aren't embedded again at every start. Embedding 50,000 chunks at every start would take about 8 minutes (calculated from a real run: 780 chunks in 7.89 s). Video 7 keeps the vectors in a vector database and searches them fast.

## How it works: inside meaning search

`demo_embed.py` shows what the video draws, with `app.py`'s own chunks, `embed()` and `similarity()`, and the same settings. Plain Python, no packages.

```
LLM_BASE_URL=http://127.0.0.1:11434/v1 python3 demo_embed.py
"Is there a fee to post them back?" → a vector of 768 numbers from nomic-embed-text: [0.014, 0.064, -0.168, -0.06, 0.044, -0.038] …

scored against all 78 chunks; the top 5:
  0.5899  source/site/returns-and-refunds.html · How to start a return
  0.5612  source/pdf/terms-of-sale.pdf · 5. Returns and refunds · part 1
  0.5439  source/pdf/terms-of-sale.pdf · 4. Delivery · part 2
  0.5437  source/site/gift-cards.html
  0.5361  source/pdf/terms-of-sale.pdf · 6. Faulty shoes

cosine for the best chunk, by hand: dot 0.5899 ÷ (1.0000 × 1.0000) = 0.5899   (the app: 0.5899)
scores by tenth (0.0–0.1 … 0.9–1.0): [0, 0, 0, 17, 40, 21, 0, 0, 0, 0]
```

- **A vector:** the question becomes 768 numbers (nomic-embed-text). On their own the numbers mean nothing to a person; what matters is how close two vectors are.
- **Cosine by hand:** multiply the two vectors number by number and add up (0.5899), then divide by their lengths. nomic-embed-text returns vectors of length 1, so here the sum is already the cosine.
- **All 78 scores:** none is below 0.3, and the gift card page scores 0.54. With this model a score of about a half does not mean related; only the order counts.
- **The 2D map** (`--out file.json`, key `map`): the vectors squeezed to two numbers with PCA, for drawing only. The question's nearest dots in the drawing are not the real top 5: squeezing bends distances, so the search uses all 768 numbers.
- **The other model:** `EMBED_MODEL=all-minilm python3 demo_embed.py` gives 384 numbers per text; for this question the return label chunk falls to 27th.

To compare embedding models, see the MTEB leaderboard (Massive Text Embedding Benchmark): https://leaderboard.mteb.org

## What changed in this folder

- `app.py`:
  - new `embed()` (calls the embedding model's OpenAI-style `/embeddings` endpoint, in batches of 64);
  - new `similarity()` (cosine similarity);
  - `VECTORS`, made when the app starts;
  - `retrieve()` now compares vectors and keeps the top `TOP_CHUNKS`;
  - the terminal shows each chunk's similarity;
  - word matching (`COMMON`, `words()`) is gone.
- Settings: `EMBED_BASE_URL`, `EMBED_MODEL`, `EMBED_API_KEY` (new).
- `demo_embed.py` (new): a whole vector, the cosine by hand, every chunk's score and a 2-D map (see "How it works").
- `Glossary.md`: four new words.

**Why batches of 64:** when we sent 500 texts in one request, Ollama refused it (`HTTP Error 400`, from its tokenizer). Batches of 64 worked every time.

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With 4–8 GB, use the smaller model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. A 4 GB Linux test box ran the 3B model without running out of memory, but left little room for anything else |
| **Free disk space** | About 3 GB on macOS · about 6 GB on Windows · Linux: model plus Ollama | The model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). We didn't measure a native Linux install |
| **Software** | [Ollama](https://ollama.com) and Python 3.10 or newer | One Python package, `pypdf` (BSD licence), in its own virtual environment: about 18 MB. Plus the embedding model `nomic-embed-text`: 274 MB (all-minilm: 45 MB) |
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
cd ai-support-assistant/06-find-by-meaning
ollama pull llama3.2
ollama pull nomic-embed-text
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
python app.py
```

It prints `Embedded 78 chunks with nomic-embed-text in … s`, then `Open http://localhost:8200`. Ask *Is there a fee to post them back?* The terminal shows the five chunks it retrieved, each with its similarity.

Then try `EMBED_MODEL=all-minilm` (after `ollama pull all-minilm`) and compare the scores.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `HTTP Error 404` when the app starts | The embedding model isn't downloaded | `ollama pull nomic-embed-text` (or the model in `EMBED_MODEL`) |
| `HTTP Error 400` when embedding | The request was too big | Keep batches small (the app sends 64) |
| `HTTP Error 501` when the app starts | `EMBED_MODEL` is a chat model (for example `llama3.2`), not an embedding model. Ollama says "This server does not support embeddings" | Use an embedding model: `nomic-embed-text` or `all-minilm` |
| The app takes long to start | Every chunk is embedded at start. More documents, longer start | Normal for now. Video 7 stores the vectors |
| Similarities all look close (0.5 to 0.6) | Normal for some models. Only the order matters | Compare which chunks come first, not the numbers |
| Different results with another model | Each model makes different vectors | Normal. Test on your own questions, as in the table above |
| Everything from video 5 (venv, ingest, chunk settings) | | See [video 5's README](../05-cut-in-the-right-place/README.md#troubleshooting) |

## New words

Embedding, vector, similarity, top k. See [Glossary.md](Glossary.md).

Next: searching it fast.
