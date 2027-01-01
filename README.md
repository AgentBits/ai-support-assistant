# AI support assistant: from guessing to RAG

Build one AI app from an empty folder to a complete, tested RAG assistant, one video at a time.

Watch the series on YouTube: [Build an AI support assistant (from guessing to RAG)](https://www.youtube.com/playlist?list=PLI5-jw9fOV1s).

The app is a customer support assistant for a made-up online shoe shop, Blue Kite Shoes. It starts out guessing. By the end it answers from the shop's own documents, shows where every answer came from, checks real orders, and keeps each customer's details to themselves.

You don't need any AI experience. A little Python helps you follow the code, and each video's folder tells you, step by step, how to install and run it yourself.

## How each video works

Every video fixes one problem that the previous video's testing found, then tests the fix and finds the next one. Each folder is the complete app as it stands at the end of that video, so you can start anywhere. Each folder also has a `Glossary.md` with every word the series has explained so far.

The shop and its customers are made up. Every reply, score and timing shown is real.

Videos 1 to 10 run on a small model on your own computer (Llama 3.2 with [Ollama](https://ollama.com)). From video 11, the answers come from a paid model, because the answers have to stick to the source and cite it.

## The videos

Start with the [Get started](https://www.youtube.com/playlist?list=PLI5-jw9fOV1s) video, first in the playlist: a six-minute tour of every problem below.

| # | Video | The problem | What you learn | Folder |
|---|---|---|---|---|
| 1 | Why it guesses | It makes up the return rule | Model, training, token, prompt, grounding | [01-why-ai-guesses](01-why-ai-guesses) |
| 2 | Follow every rule | It skips half the rule | System prompt, instructions, examples, temperature | [02-follow-every-rule](02-follow-every-rule) |
| 3 | Too big to fit | The help centre doesn't fit | Context window, retrieval, RAG | [03-too-big-to-fit](03-too-big-to-fit) |
| 4 | Messy documents | PDFs and web pages come out as junk | Loading, parsing, cleaning, metadata | [04-messy-documents](04-messy-documents) |
| 5 | Cut in the right place | Pages are too big to search well | Chunking, chunk size, overlap | [05-cut-in-the-right-place](05-cut-in-the-right-place) |
| 6 | Find by meaning | Word matching misses meaning | Embeddings, vectors, similarity, top-k | [06-find-by-meaning](06-find-by-meaning) |
| 7 | Search it fast | Search crawls at scale | Vector databases, indexes, metadata filters | [07-search-it-fast](07-search-it-fast) |
| 8 | Words still matter | It misses exact codes like order numbers | Keyword search, BM25, hybrid search | [08-words-still-matter](08-words-still-matter) |
| 9 | Best first | The right answer ranks low | Reranking, cross-encoders, MMR | [09-best-first](09-best-first) |
| 10 | Ask it better | Follow-up questions get lost | Query rewriting, conversation memory, multi-query, HyDE | [10-ask-it-better](10-ask-it-better) |
| 11 | Only from the source | It adds things the page never said | Citations, faithfulness, saying "I don't know", choosing a paid model | [11-only-from-the-source](11-only-from-the-source) |
| 12 | Is it better? | Nobody can say if a change helped | Test sets, recall@k, MRR, LLM-as-judge | [12-is-it-better](12-is-it-better) |
| 13 | Keep it fresh | Old answers after the documents change | Ingestion pipelines, incremental updates, re-indexing | [13-keep-it-fresh](13-keep-it-fresh) |
| 14 | Only what you may see | Private data leaks | Access control, multi-tenant search, personal data | [14-only-what-you-may-see](14-only-what-you-may-see) |
| 15 | Don't get tricked | Hidden instructions in a page | Prompt injection, guardrails | [15-dont-get-tricked](15-dont-get-tricked) |
| 16 | Fast and cheap | Slow answers, rising cost | Latency, caching, cost per answer | [16-fast-and-cheap](16-fast-and-cheap) |
| 17 | Look it up live | Questions that need live order data | Tool calling, agents, agentic RAG | [17-look-it-up-live](17-look-it-up-live) |
| 18 | Go live | Nobody can see what it's doing | Deployment, tracing, feedback, live evaluation | [18-go-live](18-go-live) |
| 19 | Join the dots | Questions that join several facts | Knowledge graphs, GraphRAG | [19-join-the-dots](19-join-the-dots) |
| 20 | Beyond text | Size charts are pictures, receipts are scanned | Multimodal RAG, OCR, image embeddings | [20-beyond-text](20-beyond-text) |

Next, videos 21 and 22 build the assistant again the way a real company would, with ready-made tools and frameworks, and put it live on AWS. They're coming soon.

## How it is made

- It is tested on macOS and should also run on Linux and Windows. Video 18's [SETUP.md](18-go-live/SETUP.md) has step-by-step setup for macOS and Windows. If something doesn't work, please [open an issue](https://github.com/AgentBits/ai-support-assistant/issues).
- Each folder has a "What changed" note, so you can see what the video added.

For single topics, see [agentbits-lessons](https://github.com/AgentBits/agentbits-lessons).

Made by [agentbits.tech](https://agentbits.tech). MIT licensed, see [LICENSE](LICENSE).
