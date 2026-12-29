# Glossary

Every word the series has explained so far. Each folder's glossary has all the words from the videos before it, plus the new ones. The last folder has them all.

## New in video 1: Why AI guesses

| Word | What it means | In our shop |
|---|---|---|
| **Model** | A program that reads text and writes what is likely to come next, one small piece at a time. It doesn't look facts up. | Llama 3.2 (3B) on a laptop, behind our support assistant. |
| **Training** | How a model learned: by reading a huge amount of text before we ever used it. What it "knows" is a mix of everything it read, not our shop. | It read thousands of shop pages that say "30 days", so 30 felt likely. |
| **Token** | One small piece of text, often a word or part of a word. A model reads and writes tokens, and their count is how much it has to read. | "unworn" is two tokens: "un" + "worn". Our first prompt was 67 tokens. |
| **Prompt** | Everything the model reads before it answers: our instructions, any documents we add, and the customer's message. If a fact isn't in the prompt, the model can only guess it. | At first the prompt held only "You are the support assistant…" and the question. The returns rule wasn't in it. |
| **Grounding** | Putting your own facts into the prompt so the model answers from them instead of guessing. | Adding `rules.md` to the prompt turned "30 days" into "14 days". |

## New in video 2: Follow every rule

| Word | What it means | In our shop |
|---|---|---|
| **System prompt** | The part of the prompt you write once, which the model reads before every chat: who it is, how to behave, what it knows. | `instructions.md` + `rules.md` + `examples.md`, put together by `prompt_for` in `app.py`. |
| **Instruction** | A sentence in the system prompt telling the model what to do. Small models follow some instructions better than others, so test every change. | "If the rules don't cover the question, say I don't know." Without it, the model invented a gift wrapping service. |
| **Few-shot example** | A sample question and answer in the prompt that shows the model what a good answer looks like. ("Few-shot" = a few examples.) | Showing one "I don't know" answer and one refund answer stopped it saying "I don't know" to everything. |
| **Temperature** | A setting for how often the model takes a chance on a less likely token. 0: always the most likely token, so the same answer every time. Higher (Ollama's default is 0.8): more varied answers, and more chances to be wrong. It never makes the model know more. | At 1.2, one of four answers to "How long do I have to return them?" was wrong; at 0, four of four were right. This folder uses 0. |

## New in video 3: Too big to fit

| Word | What it means | In our shop |
|---|---|---|
| **Context window** | How much text a model can read at once: its room, counted in tokens. Everything in the prompt, and the answer, must fit. The size depends on the model and on how it's run. | 32,768 tokens on our computer; 4,096 on the laptop in video 1. The whole help centre is 4,562. |
| **Retrieval** | Finding the pieces of text a question needs, before the model answers. | `retrieve()` picks the 2 help pages that share the most words with the question. |
| **RAG** | Retrieval-augmented generation: find the right text, add it to the prompt, then let the model write the answer from it. | Delivery: 2 pages sent, answered from `help/03-delivery-times.md`, with a prompt of 463 tokens instead of 4,562. |

## New in video 4: Messy documents

| Word | What it means | In our shop |
|---|---|---|
| **Document loader** | Code that reads a file, a web page or a PDF, and gives you its text. | `ingest.py` loads 30 web pages and one PDF from `source/`. |
| **Parsing** | Reading the structure of a file, its tags or its pages, to know what each piece of text is. | `PageText` reads each page's tags and keeps what is inside `<article>`. |
| **Cleaning** | Taking out everything that isn't content: menus, banners, footers, page numbers. | All 31 documents: 9,921 tokens as copied, 5,220 after cleaning. The footer's "Free delivery on orders over 50" is gone. |
| **Metadata** | Data about the data: each document's title, source, type and date. | The four lines above `---` in every file in `docs/`, for example `source: source/pdf/terms-of-sale.pdf`. |

## New in video 5: Cut in the right place

| Word | What it means | In our shop |
|---|---|---|
| **Chunk** | A small piece of a document that is searched, and sent to the model, on its own. | 78 chunks from 31 documents. The gift card answer is in `terms of sale · 5. Returns and refunds · part 2`. |
| **Chunk size** | The most text in one chunk. | `CHUNK_SIZE=80` words. 40, 150 and whole sections scored lower on our 13 questions. |
| **Overlap** | Words repeated at the start of a chunk from the end of the one before, so a cut doesn't lose what came just before it. | `CHUNK_OVERLAP=20`. The gift card chunk went from rank 11 to rank 1. |
| **Chunking strategy** | How you decide where to cut: by size, by heading, or both. | Ours: headings first, then 80-word pieces with 20 words of overlap. |

## New in video 6: Find by meaning

| Word | What it means | In our shop |
|---|---|---|
| **Embedding** | A list of numbers, made by an embedding model, that stands for the meaning of a text. | `nomic-embed-text` gives 768 numbers for each chunk and each question. |
| **Vector** | A list of numbers. Every embedding is a vector. | 78 chunk vectors, kept in `VECTORS` when the app starts. |
| **Similarity** | How close two vectors point: higher = closer in meaning (1 = the same direction). We use cosine similarity. With our model, only the order of the scores counts. | The fee question and the free-return-label chunk: 0.59, the highest of all 78. All 78 chunks score between 0.3 and 0.6, so a score of a half does not mean related. |
| **Top k** | Keeping the k best results. | `TOP_CHUNKS=5`: the five most similar chunks go into the prompt. |
