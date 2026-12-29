# 9. Best first

## The problem

A customer asked video 1's question again: *Hi, I bought shoes from you. How long do I have to return them?* Video 8's app answered:

> You can return shoes within 14 days of delivery.

The condition is missing: we only take back shoes that have not been worn. And the rule was in the prompt three times. The prompt video 8's app sent (625 tokens, counted by Ollama) had:

- the instructions: *"When you use a rule, state it completely, with all its conditions"*;
- five chunks: `returns-and-refunds · Returning shoes` and `terms-of-sale · 5. Returns and refunds · part 1`, both with the whole rule, then `warranty-and-faulty-shoes · part 2` (faulty shoes), `terms-of-sale · 5 · part 2` and `international-delivery`;
- the shop rules: *"Returns: only for shoes that have not been worn, within 14 days of delivery."*

So this isn't a search miss: the answer was in the prompt, first, and the model didn't use all of it. In video 8, 4 of the 5 wrong answers were like this.

## The fix

**Re-ranking.** Search scores each chunk without reading it next to the question: meaning search compares two vectors that were made separately, keyword search counts words. A **cross-encoder** reads the question and one chunk together, as a pair, and gives one score: how well this chunk answers this question. That is slower, so we use it on a short list: search finds 10 candidates (`CANDIDATES`), the cross-encoder scores them, and the best 5 (`TOP_CHUNKS`) go into the prompt.

For our question (scores from `BAAI/bge-reranker-base`, 0 to 1):

| Search rank | Chunk | Hybrid (RRF) | Re-ranker |
|---|---|---|---|
| 1 | returns-and-refunds · Returning shoes | 0.0328 | 0.9933 |
| 2 | terms-of-sale · 5. Returns and refunds · part 1 | 0.0318 | 0.9945 |
| 3 | warranty-and-faulty-shoes · part 2 | 0.0313 | 0.0039 |
| 4 | terms-of-sale · 5. Returns and refunds · part 2 | 0.0313 | 0.8989 |
| 5 | terms-of-sale · 6. Faulty shoes | 0.0303 | 0.0042 |
| 6 | returns-and-refunds · How to start a return | 0.0296 | 0.0366 |
| 7 | exchanges-and-sizes | 0.0296 | 0.0115 |
| 8 | returns-and-refunds · Refunds | 0.0286 | 0.0920 |
| 9 | international-delivery | 0.0161 | 0.0084 |
| 10 | warranty-and-faulty-shoes · part 3 | 0.0152 | 0.0121 |

After re-ranking, all five chunks in the prompt are about returns, the prompt is shorter (509 tokens), and the reply is:

> You can return shoes within 14 days of delivery, and only if they have not been worn.

(Asking search for 10 instead of 5 changes the merged list a little: `international-delivery` is 9th here, 5th in video 8.) Scoring 10 chunks took 25 to 38 ms with bge and 5 to 12 ms with MiniLM on a Mac Studio (M5 Max), after the first call, which is slower; loading the model takes a few seconds.

**Near-duplicate filter** (`DEDUP`). The returns page and the terms both hold the rule; their vectors have a cosine similarity of 0.944. The filter skips a chunk at least `DEDUP` similar to one already kept, to leave room for something new. It is a simpler cousin of **MMR** (maximal marginal relevance, [Carbonell and Goldstein, 1998](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf)), which weighs relevance against similarity to what's already picked instead of using a fixed cut-off. With `DEDUP=0.9` on our question, "Returning shoes" is skipped and `warranty-and-faulty-shoes · part 3` moves up into 5th place, and the reply drops the condition again: *"You have 14 days from the date of delivery to return the shoes."* So for this question, which chunks went in changed the answer, even though the rule was in the prompt each time (one run each, at temperature 0; the order changed too, so this doesn't isolate one cause). Models don't always use everything in their prompt.

**Options considered:**

| Option | What it is | Here |
|---|---|---|
| `cross-encoder/ms-marco-MiniLM-L6-v2` | 22.7 million parameters, Apache-2.0, trained on MS MARCO (web search questions), English. Scores are not 0 to 1: higher is better | Tested |
| `BAAI/bge-reranker-base` | 278 million parameters (about 12× bigger, calculated: 278 ÷ 22.7), MIT, English and Chinese, scores 0 to 1 | Tested, **picked** |
| Other open cross-encoders (for example `BAAI/bge-reranker-v2-m3`, `mixedbread-ai/mxbai-rerank-base-v1`) | Same idea; check each model's page for its size, languages and licence | Not tested |
| Online re-ranking services (Cohere Rerank, Voyage AI, Jina AI) | You send the question and the chunks; needs a key and costs money per call | Not tested |
| A chat model as re-ranker | Ask an LLM to pick or order the chunks | Not tested |
| `DEDUP` / MMR | Drop near-duplicates | Tested (`DEDUP`); off by default |

Model facts are from the models' Hugging Face pages.

**Outcome.** 19 questions, one run each, hybrid search, `llama3.2` at temperature 0 on a Mac Studio. ✓ = the right answer with every condition, scored as in every video. Answer chunk: 18, because our pages don't answer the cookie question.

| Setting | Answer chunk 1st in the prompt | Answer chunk in the prompt | Right answers |
|---|---|---|---|
| `RERANK=none` (video 8; all 19 replies identical) | 13 / 18 | 17 / 18 | **14 / 19** |
| MiniLM, 10 candidates | 14 / 18 | 17 / 18 | 10 / 19 |
| MiniLM, 10 candidates, `DEDUP=0.95` | 14 / 18 | 17 / 18 | 10 / 19 |
| MiniLM, 10 candidates, `DEDUP=0.9` | 14 / 18 | 17 / 18 | 12 / 19 |
| MiniLM, **20** candidates, `DEDUP=0.95` | 14 / 18 | 16 / 18 | 11 / 19 |
| **bge, 10 candidates** (default) | **16 / 18** | **18 / 18** | 13 / 19 |
| bge, 10 candidates, `DEDUP=0.9` | 16 / 18 | 18 / 18 | 12 / 19 |

We keep bge on because it puts the answer chunk first most often and finds it for every question. But **no re-ranking setting got more answers right** than no re-ranking (13 at best, against 14), and it costs memory (1,125 MB against 148 MB for the app), a 1.1 GB download and 1.2–1.4 GB of packages. `RERANK=none` is one setting away. One question apart is close to the noise, and we picked these settings on the same 19 questions, so they're a best case; the real test is new questions (video 12).

Question by question, no re-ranking against bge (answer chunk: 1st = first in the prompt, ✓ = in the prompt, ✗ = not found; then the answer):

| Question | `RERANK=none` | bge (with its reply) |
|---|---|---|
| How long does delivery take? | 1st / ✓ | 1st / ✓ Delivery takes 2 to 4 working days after the order leaves our warehouse. |
| How long do I have to return them? (video 1's question) | 1st / ✗ | 1st / ✓ You can return shoes within 14 days of delivery, and only if they have not been worn. |
| Can I return shoes I wore once? | 1st / ✓ | 1st / ✓ No, you can only return shoes that have not been worn. |
| Do you sell gift cards? | 1st / ✓ | 1st / ✓ Yes, we sell gift cards online, sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | 1st / ✓ | 1st / ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Where is my parcel? | ✗ / ✗ | ✓ / ✗ I don't know. Please contact the shop to ask. |
| How long does delivery to Canada take? | 1st / ✓ | 1st / ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. |
| How much is delivery to the United States? | 1st / ✓ | 1st / ✓ Delivery to the United States costs 15. |
| What happens if my parcel is lost? | 1st / ✓ | 1st / ✓ If a parcel is lost, we will send a replacement or refund you in full. |
| Do you offer free delivery? | ✓ / ✓ | ✓ / ✗ I don't know. Please contact the shop to ask. |
| How do I manage my cookie settings? | – / ✓ | – / ✓ I don't know. Please contact the shop. |
| Can I return a gift card? | 1st / ✗ | 1st / ✗ I don't know. Please contact the shop to ask about returning a gift card. |
| Can I send them back? | 1st / ✓ | 1st / ✗ Yes, you can start a return by replying to your order email with your order number, and we will send a free return label within one working day. |
| My shoes are too small. Can I swap them for a bigger size? | 1st / ✓ | 1st / ✓ No, we don't swap shoes directly. Return the pair and place a new order for the size you need, so you get it as fast as possible. |
| Is there a fee to post them back? | 1st / ✗ | 1st / ✗ I don't know. Please contact the shop to ask. |
| How do I get my money back? | 1st / ✓ | 1st / ✓ Refunds go back to the card or account you paid with, within 5 working days of approval. |
| Is the KL-4071 waterproof? | ✓ / ✗ | 1st / ✗ No, the KL-4071 (Summit Hiker) is not waterproof. |
| Is the Trail Runner waterproof? | ✓ / ✓ | 1st / ✓ Yes, the Trail Runner is waterproof. |
| How much is the BK-2230? | ✓ / ✓ | 1st / ✓ The price of the Ridge Boot with product code BK-2230 is 109. |

- **Fixed:** video 1's question.
- **Got worse:** *Do you offer free delivery?* The re-ranker scored every candidate below 0.002, and the one price chunk it kept (`terms-of-sale · 4. Delivery · part 1`) came 5th of 5. *Can I send them back?* The reply is true, but it skips "within 14 days" and "not worn", so it's ✗, as in every video.
- **Still wrong, in a new way:** *Is the KL-4071 waterproof?* Its row came first (re-ranker 0.986), and the model said "No, the KL-4071 (Summit Hiker) is not waterproof." The Summit Hiker is KL-4107, in the same chunk; the KL-4071 is the Trail Runner, waterproof. Video 8 said "I don't know".
- *Where is my parcel?* The chunk with the answer is now in the prompt, but the reply is still "I don't know".

Better chunks, not better answers. Making the model use what it gets is video 11.

**Follow-up questions.** Search only reads the last message. Three follow-ups, each after its first question:

| First question → follow-up | `RERANK=none` | bge |
|---|---|---|
| Do you sell gift cards? → Can I return one? | No, gift cards cannot be returned. ✓ | I don't know. Please contact the shop to ask. ✗ |
| How much is the BK-2230? → Is it waterproof? | I don't know. Please contact the shop to ask. ✗ | I don't know. Please contact the shop to ask. ✗ |
| How long does delivery take? → And to Canada? | I don't know. Please contact the shop to ask. ✗ | I don't know. Please contact the shop to ask. ✗ |

*Can I return one?* on its own found chunks about returning shoes; without re-ranking, the chunk saying "Gift cards cannot be returned." was 5th, and bge dropped it. *Is it waterproof?* never found the BK-2230 row. For *And to Canada?* the country table was found, 1st, in both, and the model still said it didn't know. 1 of 3 against 0 of 3 is one question apart, and the same app without re-ranking said "I don't know. Please contact the shop to ask about returning a gift card." to *Can I return a gift card?* asked directly, with the answer chunk 1st. Neither handles follow-ups; video 10 rewrites the question before searching.

Notes on our help centre (unchanged from video 8): the waterproofing page says all our shoes have a waterproof membrane, while the product list marks 9 of 20 shoes "Waterproof: No"; and our delivery pages give no currency, so the "£4" in a reply is the model's addition.

## How it works: inside re-ranking

`demo_rerank.py` shows what the video draws. It uses `app.py`'s own `search()`, `retrieve()`, settings and cross-encoder, so every number is what the app sees. This is its output on a Mac Studio:

```
python demo_rerank.py
"Hi, I bought shoes from you. How long do I have to return them?"

search (hybrid) finds 10 candidates; the re-ranker (BAAI/bge-reranker-base) scores each pair:
  search rank  meaning   re-ranker  new rank  chunk
      1        0.838    0.9933       2      returns-and-refunds.html · Returning shoes
      2        0.829    0.9945       1      terms-of-sale.pdf · 5. Returns and refunds · part 1
      3        0.748    0.0039      10      warranty-and-faulty-shoes.html · part 2
      4        0.734    0.8989       3      terms-of-sale.pdf · 5. Returns and refunds · part 2
      5        0.734    0.0042       9      terms-of-sale.pdf · 6. Faulty shoes
      6        0.667    0.0366       5      returns-and-refunds.html · How to start a return
      7        0.688    0.0115       7      exchanges-and-sizes.html
      8        0.667    0.0920       4      returns-and-refunds.html · Refunds
      9        0.577    0.0084       8      international-delivery.html
     10        0.726    0.0121       6      warranty-and-faulty-shoes.html · part 3

one pair as the cross-encoder reads it: 68 tokens, question and chunk joined:
  <s> ▁Hi , ▁I ▁bought ▁shoes ▁from ▁you . ▁How ▁long ▁do ▁I ▁have ▁to ▁return ▁them ? </s> </s> ▁Return s ▁and ▁refund s ▁· ▁Return ing …

time on this computer: 10 pairs 29 ms (median of 5); all 83 chunks 229 ms; model load 1.5 s

near duplicates among the 10 (cosine of their vectors), the closest pairs:
  0.957  warranty-and-faulty-shoes.html · part 2  ~  warranty-and-faulty-shoes.html · part 3
  0.944  returns-and-refunds.html · Returning shoes  ~  terms-of-sale.pdf · 5. Returns and refunds · part 1
  0.893  terms-of-sale.pdf · 5. Returns and refunds · part 1  ~  terms-of-sale.pdf · 5. Returns and refunds · part 2
  0.869  terms-of-sale.pdf · 5. Returns and refunds · part 2  ~  returns-and-refunds.html · Refunds
  0.850  warranty-and-faulty-shoes.html · part 2  ~  terms-of-sale.pdf · 6. Faulty shoes
filter at 0.9: skips returns-and-refunds.html · Returning shoes (0.944 like terms-of-sale.pdf · 5. Returns and refunds · part 1)

the app's own five chunks and the prompt's size (tokens, counted by the chat model):
  none                    625 tokens · returns-and-refunds.html · Returning shoes, terms-of-sale.pdf · 5. Returns and refunds · part 1, warranty-and-faulty-shoes.html · part 2, terms-of-sale.pdf · 5. Returns and refunds · part 2, international-delivery.html
  re-ranker               509 tokens · terms-of-sale.pdf · 5. Returns and refunds · part 1, returns-and-refunds.html · Returning shoes, terms-of-sale.pdf · 5. Returns and refunds · part 2, returns-and-refunds.html · Refunds, returns-and-refunds.html · How to start a return
  re-ranker + filter 0.9  508 tokens · terms-of-sale.pdf · 5. Returns and refunds · part 1, terms-of-sale.pdf · 5. Returns and refunds · part 2, returns-and-refunds.html · Refunds, returns-and-refunds.html · How to start a return, warranty-and-faulty-shoes.html · part 3
```

- **Two ways to score a chunk:** search compares two vectors made separately (meaning) or counts shared words (keyword). The cross-encoder reads the question and the chunk joined into one input (the tokens above) and gives one score.
- **The funnel:** search finds `CANDIDATES` (10) chunks out of all 83, the cross-encoder scores those, and the best `TOP_CHUNKS` (5) go into the prompt. Scoring all 83 for every question took about eight times as long here (229 ms against 29 ms for 10).
- **Near duplicates:** two chunks whose vectors have a similarity at or above `DEDUP` count as the same, and the later one is skipped. MMR (maximal marginal relevance, Carbonell and Goldstein, 1998) is a more careful version: it picks each next chunk for relevance minus similarity to the chunks already picked.
- **The last lines** check the demo against the app itself: the five chunks it would send, with no re-ranker, with it, and with the filter at 0.9, and the prompt's size counted by the chat model.
- Try another question: `python demo_rerank.py "Do you offer free delivery?"`. Every re-ranker score stays below 0.003: the model is unsure about all ten candidates.

## What changed in this folder

- `app.py`:
  - four new settings: `CANDIDATES`, `RERANK`, `RERANK_MODEL`, `DEDUP`;
  - the old `retrieve()` is now `search()`, and also returns each chunk's vector (the hybrid query is called `query` inside it);
  - a new `retrieve()`: candidates → cross-encoder scores → sorted → the best `TOP_CHUNKS`, skipping near-duplicates (it fetches `CANDIDATES` when re-ranking or when `DEDUP` is below 1);
  - `similarity()` (cosine similarity, back from video 6) and `import math`;
  - the app loads the cross-encoder when it starts, and prints which one.
- `demo_rerank.py` (new): the candidates and their scores, the time it takes, and the near-duplicate filter (see "How it works").
- `requirements.txt`: `sentence-transformers==6.3.0`, the library that runs the cross-encoder (it brings PyTorch).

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

**This folder has been tested on macOS only so far** (Python 3.12 and 3.15, sentence-transformers 6.3.0, PyTorch 2.16). It uses nothing specific to one system, but PyTorch is a big download; check [pytorch.org](https://pytorch.org/get-started/locally/) if pip can't find a version for your computer.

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
cd ai-support-assistant/09-best-first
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
Open http://localhost:8200
```

Every question prints a `retrieved:` line with the five chunks and their re-ranker scores. To compare, start it again with `RERANK=none` and ask the same question.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `ModuleNotFoundError: No module named 'sentence_transformers'` | You're using video 8's virtual environment, or you didn't install this folder's requirements | In this folder: make the `.venv` and run `pip install -r requirements.txt` |
| `Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN …` | The model comes from Hugging Face without signing in | Harmless. A free Hugging Face token only raises download limits |
| `huggingface_hub.errors.RepositoryNotFoundError: 401 Client Error.` … ``Please make sure you specified the correct `repo_id` and `repo_type`.`` | `RERANK_MODEL` has a typo, or the model doesn't exist | Copy the name from the model's Hugging Face page, for example `BAAI/bge-reranker-base` |
| `OSError: We couldn't connect to 'https://huggingface.co' to load the files, and couldn't find them in the cached files.` | No internet on the first start (or with a new `RERANK_MODEL`) | Connect once; after the first download it works offline |
| The first question takes longer | The first re-ranking call is slower than the rest (up to 0.7 s on a Mac Studio) | Normal |
| `pip install` takes long or fails on a big download | PyTorch is large (most of the 1.2–1.4 GB) | Retry on a good connection; check [pytorch.org](https://pytorch.org/get-started/locally/) for your computer |
| Out of memory, or everything slows down | The bge re-ranker adds about 1 GB to the app | `RERANK_MODEL=cross-encoder/ms-marco-MiniLM-L6-v2`, or `RERANK=none` |
| Everything from video 8 (keyword index, tables, errors) | | See [video 8's troubleshooting](../08-words-still-matter/README.md#troubleshooting) |

## New words

Re-ranking, cross-encoder, near-duplicate filter (MMR). See [Glossary.md](Glossary.md).

Next: ask it better.
