# 8. Words still matter

## The problem

A customer asked: *How much is the BK-2230?* Video 7's app answered:

> I don't know. Please contact the shop to ask.

The answer is on the shop's product list: *"Ridge Boot: Product code: BK-2230; … Price: 109."* But meaning search didn't find that chunk:

```
$ python search.py "How much is the BK-2230?" --mode meaning
1. 0.478  source/site/our-shoes.html · part 5  (web page, updated 2026-03-01)
2. 0.468  source/site/price-matching.html · part 1  (web page, updated 2026-03-01)
3. 0.454  source/site/our-shoes.html · part 3  (web page, updated 2026-03-01)
4. 0.439  source/pdf/terms-of-sale.pdf · 1. About these terms · part 1  (PDF, updated 2026-03-01)
5. 0.429  source/site/size-guide-adults.html · part 1  (web page, updated 2026-03-01)
```

To an embedding model, a product code is a few odd letters and numbers, and it looks like every other code. The row is in `our-shoes · part 2`, not in the top five.

## The fix

**Keyword search** finds the chunks that contain the question's words, using a keyword (full-text) index, like the index at the back of a book. Matches are scored with **BM25**: words that appear more often in a chunk count more, and rare words count most. A product code is rare, so the chunk that contains it scores high. LanceDB's keyword index splits `BK-2230` into two words, `bk` (in every BK- product) and `2230` (only in part 2); the rare `2230` does the work:

```
$ python search.py "How much is the BK-2230?" --mode keyword
1. 7.38  source/site/our-shoes.html · part 2  (web page, updated 2026-03-01)
2. 3.78  source/site/our-shoes.html · part 3  (web page, updated 2026-03-01)
3. 3.73  source/site/contact-us.html · part 1  (web page, updated 2026-03-01)
```

But keyword search has the old problem: *Is there a fee to post them back?* doesn't find the answer ("…we send a free return label…"), because none of the words match.

So we use both: **hybrid search** runs meaning search and keyword search, then merges the two lists with **reciprocal rank fusion (RRF)**. From each list a chunk gets 1 ÷ (60 + its rank), and the points are added up; K = 60 is LanceDB's default ([Cormack et al., 2009](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)).

```
$ python search.py "How much is the BK-2230?" --mode hybrid
1. 0.032  source/site/our-shoes.html · part 3  (web page, updated 2026-03-01)
2. 0.0164  source/site/our-shoes.html · part 5  (web page, updated 2026-03-01)
3. 0.0164  source/site/our-shoes.html · part 2  (web page, updated 2026-03-01)
4. 0.0161  source/site/price-matching.html · part 1  (web page, updated 2026-03-01)
5. 0.0159  source/site/contact-us.html · part 1  (web page, updated 2026-03-01)
```

`our-shoes part 3` (3rd by meaning, 2nd by keyword) gets 1/63 + 1/62 = 0.0320 and comes first. `our-shoes part 2`, which holds BK-2230, was 1st by keyword only: 1/61 = 0.0164, 3rd. A chunk high in both lists wins. Here the winner doesn't hold the answer: part 2 is 3rd, still in the prompt, and that was enough for the right reply.

Other ways to merge: weighted scores, or a model that rereads the chunks (video 9). BM25 keyword search is also built into Elasticsearch and SQLite FTS5, and Postgres gets it with an extension such as ParadeDB's pg_search (its built-in full-text search ranks with ts_rank); we use LanceDB's own full-text index, so everything stays in one table.

**Outcome:**

> **How much is the BK-2230?** The price of the Ridge Boot with product code BK-2230 is 109.

**All three modes, 19 questions** (video 7's 16 plus 3 product questions; each cell: answer chunk retrieved / answer right; 18 for chunks, because our pages don't answer the cookie question):

| Mode | Answer chunk retrieved | Right answers |
|---|---|---|
| meaning (video 7, identical replies) | 15 / 18 | 13 / 19 |
| keyword | 15 / 18 | 14 / 19 |
| **hybrid** (default) | 17 / 18 | 14 / 19 |

| Question | meaning | keyword | hybrid (with its reply) |
|---|---|---|---|
| How long does delivery take? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ Delivery takes 2 to 4 working days after the order leaves our warehouse. |
| How long do I have to return them? (video 1's question) | ✓ / ✗ | ✓ / ✓ | ✓ / ✗ You can return shoes within 14 days of delivery. |
| Can I return shoes I wore once? | ✓ / ✗ | ✓ / ✓ | ✓ / ✓ No, you can only return shoes that have not been worn. |
| Do you sell gift cards? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ Yes, we sell gift cards online, sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Where is my parcel? | ✗ / ✗ | ✗ / ✗ | ✗ / ✗ I don't know. Please contact the shop to ask. |
| How long does delivery to Canada take? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. |
| How much is delivery to the United States? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ Delivery to the United States costs 15. |
| What happens if my parcel is lost? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ If a parcel is lost, we will send a replacement or refund you in full. |
| Do you offer free delivery? | ✓ / ✓ | ✗ / ✗ | ✓ / ✓ No, delivery costs £4, whatever the size of the order. |
| How do I manage my cookie settings? | – / ✓ | – / ✓ | – / ✓ I don't know. Please contact the shop. |
| Can I return a gift card? | ✓ / ✓ | ✓ / ✗ | ✓ / ✗ I don't know. Please contact the shop to ask about returning a gift card. |
| Can I send them back? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ Yes, you can return shoes within 14 days of delivery, and only if they have not been worn. |
| My shoes are too small. Can I swap them for a bigger size? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ No, we don't swap shoes directly. Return the pair and place a new order for the size you need, so you get it as fast as possible. |
| Is there a fee to post them back? | ✓ / ✓ | ✗ / ✗ | ✓ / ✗ I don't know. Please contact the shop to ask. |
| How do I get my money back? | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ You will receive a refund to the card or account you paid with, within 5 working days of approval by a person in our shop. |
| Is the KL-4071 waterproof? | ✓ / ✗ | ✓ / ✗ | ✓ / ✗ I don't know. Please contact the shop to ask. |
| Is the Trail Runner waterproof? | ✗ / ✗ | ✓ / ✓ | ✓ / ✓ Yes, according to the help pages, the Trail Runner has a waterproof membrane. |
| How much is the BK-2230? | ✗ / ✗ | ✓ / ✓ | ✓ / ✓ The price of the Ridge Boot with product code BK-2230 is 109. |

Hybrid fixed the BK-2230, the Trail Runner and "Can I return shoes I wore once?". It lost two that meaning answered: the fee question and "Can I return a gift card?". One run each, on the same questions.

Note: the hybrid Trail Runner reply adds "has a waterproof membrane", which comes from the general waterproofing page, not from the product row. The core answer (yes) is right; answers that add things will be video 11's subject. It also shows a contradiction in our help centre: the waterproofing page says all our shoes have a waterproof membrane, while the product list marks 9 of 20 shoes "Waterproof: No".

Also: the hybrid free-delivery reply says "No, delivery costs £4, whatever the size of the order."; our delivery pages give no currency, so any currency sign in a reply is the model's addition.

**What still goes wrong.** In 4 of the 5 wrong hybrid answers, the chunk with the answer was already in the prompt: 1st for the fee question, the gift card and video 1's question; 3rd for the KL-4071. The chunks around it seem to pull the model away. Where is my parcel? is still not found. Video 9 puts the best chunk first and drops near-duplicates.

## How it works: inside keyword and hybrid search

`demo_words.py` shows what the video draws. It opens the table `index.py` saved and runs the same three searches as `app.py`, and every number it works out by hand is printed next to LanceDB's own.

```
python demo_words.py
"How much is the BK-2230?"  ·  the chunk with the answer: our-shoes.html · part 2

keyword index: 784 different words (stems) kept in 83 chunks; 75 common words left out
question words: (how) much (is) (the) bk 2230    (left out in brackets)
  much     → contact-us.html · part 1 ×1
  bk       → our-shoes.html · part 2 ×3, our-shoes.html · part 3 ×2
  2230     → our-shoes.html · part 2 ×1

BM25 by hand (k1 1.2, b 0.75, 83 chunks, average length 40.1 words)
  7.375 = bk 4.534 + 2230 2.842          LanceDB 7.375  our-shoes.html · part 2
  3.777 = bk 3.777                       LanceDB 3.777  our-shoes.html · part 3
  3.726 = much 3.726                     LanceDB 3.726  contact-us.html · part 1

meaning: the answer chunk is 8th of 83; top 5:
  0.478  our-shoes.html · part 5
  0.468  price-matching.html · part 1
  0.454  our-shoes.html · part 3
  0.439  terms-of-sale.pdf · 1. About these terms · part 1
  0.429  size-guide-adults.html · part 1

keyword: the answer chunk is 1st

reciprocal rank fusion by hand (1 / (60 + rank) from each list):
  0.0320 = 1/(60+3)  + 1/(60+2)  our-shoes.html · part 3
  0.0164 = 1/(60+1)  + —         our-shoes.html · part 5
  0.0164 = —         + 1/(60+1)  our-shoes.html · part 2
  0.0161 = 1/(60+2)  + —         price-matching.html · part 1
  0.0159 = —         + 1/(60+3)  contact-us.html · part 1
  0.0156 = 1/(60+4)  + —         terms-of-sale.pdf · 1. About these terms · part 1
  0.0154 = 1/(60+5)  + —         size-guide-adults.html · part 1
LanceDB hybrid (RRF):      our-shoes.html · part 3 0.0320, our-shoes.html · part 5 0.0164, our-shoes.html · part 2 0.0164, price-matching.html · part 1 0.0161, contact-us.html · part 1 0.0159

weighted by hand (each list rescaled to 0..1, then 0.7 x meaning + 0.3 x keyword):
  0.700 = 0.7 x 1.000 + 0.3 x   —    our-shoes.html · part 5
  0.550 = 0.7 x 0.785 + 0.3 x   —    price-matching.html · part 1
  0.355 = 0.7 x 0.501 + 0.3 x 0.014  our-shoes.html · part 3
  0.300 = 0.7 x   —   + 0.3 x 1.000  our-shoes.html · part 2
  0.146 = 0.7 x 0.209 + 0.3 x   —    terms-of-sale.pdf · 1. About these terms · part 1
LanceDB weighted (0.7 meaning, 0.3 keyword): our-shoes.html · part 5 0.700, price-matching.html · part 1 0.550, our-shoes.html · part 3 0.355, our-shoes.html · part 2 0.300, terms-of-sale.pdf · 1. About these terms · part 1 0.146
```

- **The keyword index:** each word, and the chunks it is in. Very common words (stop words such as *how*, *is*, *the*) are left out, and words are cut to their stem (*waterproofing* counts as *waterproof*). Punctuation splits words, so `BK-2230` becomes `bk` and `2230`. The script finds the stop words by asking the index for every word in our chunks.
- **BM25:** for each of the question's words in a chunk, how often it appears, how rare it is (`ln(1 + (N − n + 0.5) / (n + 0.5))` for a word in n of N chunks) and how long the chunk is compared with the average. With k1 = 1.2 and b = 0.75, the usual settings, the sums equal LanceDB's scores.
- **Reciprocal rank fusion** (LanceDB's default for hybrid search): each list's top 5; a chunk gets 1 ÷ (60 + its rank) from each list it is in. On equal points the chunk from the meaning list comes first. The 60 comes from Cormack, Clarke and Büttcher (2009), who found the exact number is not critical.
- **Weighted scores:** each list's top 5 stretched to 0…1, then 0.7 × meaning + 0.3 × keyword. LanceDB marks this reranker (`LinearCombinationReranker`) as deprecated.
- Try other questions: `python demo_words.py "Is there a fee to post them back?" --answer "free return label"` shows keyword search finding nothing useful, and meaning search finding the answer first.

## What changed in this folder

- `index.py`: also builds a keyword index on the text column (`create_index("text", config=FTS())`).
- `app.py`: a new setting, `SEARCH_MODE` (meaning, keyword, hybrid); `retrieve()` does all three; scores print with 3 significant figures (RRF scores are small).
- `search.py`: a `--mode` option.
- `demo_words.py` (new): the keyword index, BM25 by hand, and both ways to merge the lists (see "How it works").

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With 4–8 GB, use the smaller model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. A 4 GB Linux test box ran the 3B model without running out of memory, but left little room for anything else |
| **Free disk space** | About 3 GB on macOS · about 6 GB on Windows · Linux: model plus Ollama | The model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). We didn't measure a native Linux install |
| **Software** | [Ollama](https://ollama.com) and Python 3.10 or newer | Two Python packages, `pypdf` and `lancedb` (both open source), in a virtual environment: about 390 MB. Plus the embedding model `nomic-embed-text`: 274 MB |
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
cd ai-support-assistant/08-words-still-matter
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
| `SEARCH_MODE` | `hybrid` | `meaning` (video 7's way), `keyword` (BM25 only) or `hybrid` (both, merged with RRF). Compare them on your own questions |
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
python index.py
python app.py
```

`index.py` now also prints `Built a keyword (full-text) index on the text column`. The app prints `Opened table 'chunks' with 83 chunks · search: hybrid`. Compare the modes with `python search.py "your question" --mode keyword` (or `meaning`, `hybrid`).

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `Cannot perform full text search unless an INVERTED index has been created on at least one column` | The table was built by video 7's `index.py`, without the keyword index | Run this folder's `python index.py` |
| `DeprecatedWarning: create_fts_index is deprecated` | You used the older call from another tutorial | Use `create_index("text", config=FTS())`, as in `index.py` |
| Hybrid scores look tiny (0.016, 0.032) | RRF scores are 1 ÷ (60 + rank), added up | Normal; only the order matters |
| Everything from video 7 (tables, errors, venv) | | See [video 7's troubleshooting](../07-search-it-fast/README.md#troubleshooting) |

## New words

Keyword search, BM25, hybrid search, reciprocal rank fusion (RRF). See [Glossary.md](Glossary.md).

Next: best first.
