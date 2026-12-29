# 3. Too big to fit

## The problem

In video 2, the assistant followed every rule, but our rules say nothing about delivery:

> **How long does delivery take?**
>
> **I don't know.** Please contact the shop to ask.

A customer then emailed our support team, who looked it up: 2 to 4 working days. The answer was on our own help centre the whole time (`help/03-delivery-times.md`). The model never saw it, because the prompt held only our short list of rules. All replies here are real, from Llama 3.2 (3B) on our computer.

## The fix

| Option | What happened | Picked? |
|---|---|---|
| Put the whole help centre (30 pages) in the prompt | Correct ("Delivery takes 2 to 4 working days after the order has left our warehouse."), but the prompt is 4,562 tokens for every question. On this computer Ollama gives the model a room (context window) of 32,768 tokens, so it fits; on the laptop in video 1 the room was 4,096, and it didn't. At about 145 tokens a page, about 225 pages would fill even this room (calculated: (32,768 − 214) ÷ 144.7) | No |
| **Send only the pages the question needs (retrieval)** | `retrieve()` scores every page by how many of the question's words it contains and puts the best 2 in the prompt: 463 tokens instead of 4,562 | **Yes** |

Finding the right text first, and then letting the model answer from it, is called **RAG**: retrieval-augmented generation. This folder is our first one.

**Outcome** (8 questions, this folder's app):

| Question | Retrieved | Answer |
|---|---|---|
| How long does delivery take? | delivery times, returns and refunds | Delivery takes 2 to 4 working days after the order has left the warehouse. |
| Do you sell gift cards? | gift cards, payment methods | Yes, we sell gift cards, which can be purchased online and sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | payment methods, pre-orders | We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Hi, I bought shoes from you. How long do I have to return them? | returns and refunds, exchanges | You can return shoes within 14 days of delivery, and only if they have not been worn. |

**One order fix:** with the rules *before* the help pages, the return answer dropped "not worn" again ("You can return shoes within 14 days of delivery."). The returns page's sentence puts the 14 days first and the condition second, and the model copied only the first half. With the rules *after* the help pages, it gave the whole rule. That held for this question with this model; on the other five test questions the order only changed the wording.

**Test** (8 questions; ✓ = answered from the right page, with every condition): **7 of 8** on the help pages as tidy files, **5 of 8** on the same pages as they are on our website.

**What still goes wrong:**

- **Word matching misses meaning.** "Where is my parcel?" retrieved nothing and got "I don't know. Please contact the shop to ask.", though `help/05-order-tracking.md` explains how to track an order. The page never says "parcel", and `retrieve()` matches whole words only. Video 6 searches by meaning.
- **Real pages are messy.** On the help centre as it is on our website (menu, cookie banner and footer on every page), "Do you sell gift cards?" retrieved the returns and exchanges pages: every page tied on "gift" and "cards" from the footer, and the app kept the first two files. The answer was a thin "Yes, we do sell gift cards.". The return answer lost "not worn" again ("You can return shoes within 14 days of delivery."), because the footer says "14-day returns". Video 4 cleans documents before the model sees them.

## How it works: the context window and retrieval, step by step

Two small scripts show what the video draws. Both are plain Python, like the app, and use the app's own code and settings.

**`demo_tokens.py`: how big is the help centre to the model?** It asks the model's server to count the tokens of each part of the prompt. Every reply says how many tokens it read (`prompt_tokens`). An empty prompt still costs 25 tokens for llama3.2 (the chat template), so that is taken off each part.

```
python3 demo_tokens.py
```

With llama3.2 on Ollama (the video's run):

| Part | Tokens |
|---|---|
| All 30 help pages | 4,342 (about 145 a page; the delivery page 89, the adult size guide 196) |
| instructions.md · rules.md · examples.md | 97 · 32 · 54 |
| The question "How long does delivery take?" | 6 |
| Chat template (an empty prompt) | 25 |
| Headings and line breaks between the parts | 6 |
| **The whole prompt** | **4,562** |
| Only the 2 retrieved pages (what the app sends) | 463 |

**What happens when the prompt doesn't fit.** We sent the whole 4,562-token prompt with a room of 4,096 tokens (`num_ctx`, as on the laptop in video 1). Ollama's log said `truncating input prompt limit=2050 prompt=4562 keep=4 new=2050`. When a prompt is too long, Ollama keeps the first few tokens and the end, and leaves about half the room free for the answer. In its code (version 0.40.25): 4,096 − (4,096 − 4) ÷ 2 = 2,050 tokens kept. So the front was cut: our instructions, our rules and the first 16 pages. Asked "Who are you?", the model said "I am an artificial intelligence language model…"; asked about delivery, it made up "3-5 working days". With the full room, the same prompt gave "I am the customer support assistant of Blue Kite Shoes…" and "2 to 4 working days".

**`demo_retrieve.py`: watch `retrieve()` work.** It prints the question's words, the little words left out (`COMMON`), every page that contains a word with its count (and how many pages contain none), then what `retrieve()` keeps.

```
python3 demo_retrieve.py "How long does delivery take?"
```

```
How long does delivery take?
  words: how long does delivery take
  left out: how long does
  kept: delivery take
  2  03-delivery-times.md                     delivery take
  1  01-returns-and-refunds.md                delivery
  1  04-international-delivery.md             delivery
  1  05-order-tracking.md                     delivery
  1  06-changing-or-cancelling-an-order.md    delivery
  1  09-size-guide-adults.md                  take
  0  (24 pages contain none of the words)
  retrieved: 03-delivery-times.md, 01-returns-and-refunds.md
```

Five pages tie with a count of 1 (four say "delivery", the adult size guide says "take"). When pages tie, the one that comes first in the folder wins, because Python's sort keeps the original order. So the second page is returns and refunds. Run it with no question to see the video's eight test questions; "Where is my parcel?" keeps only "parcel", no page contains it, and nothing is retrieved.

## What changed in this folder

Compared with `02-follow-every-rule`:

- `help/` (new): the help centre, one Markdown file per page (30 pages).
- `app.py`:
  - `retrieve()` picks the best help pages for each question.
  - `prompt_for()` puts them in the prompt, with the rules last.
  - The terminal prints `retrieved: …` for every question.
  - It now talks to the OpenAI-style chat endpoint (`/v1/chat/completions`), and the settings have general names (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`), plus `TOP_PAGES`.
- `instructions.md`: now says "the shop rules and the help pages".
- `demo_tokens.py` and `demo_retrieve.py` (new): the scripts behind the video's drawings (see "How it works").
- `Glossary.md`: adds context window, retrieval and RAG.

## How to run it

### What you need

| | Minimum | Notes |
|---|---|---|
| **Operating system** | macOS 14 (Sonoma) or newer · Windows 10 22H2 or newer · a 64-bit Linux (x86-64 or ARM64) | From Ollama's docs |
| **Processor** | Any 64-bit processor | A Mac with an M-series chip, or a PC with a supported NVIDIA or AMD graphics card, is faster, but neither is required |
| **Memory (RAM)** | 8 GB in the computer. With 4–8 GB, use the smaller model | The 3B model needs about 3 GB free while it answers (2.6–2.8 GB measured); the 1B model about 1.8 GB. A 4 GB Linux test box ran the 3B model without running out of memory, but left little room for anything else |
| **Free disk space** | About 3 GB on macOS · about 6 GB on Windows · Linux: model plus Ollama | The model is 2.0 GB (1B: 1.3 GB). Ollama itself is 0.6 GB on macOS (measured) and needs 4 GB on Windows (Ollama's docs). We didn't measure a native Linux install |
| **Software** | [Ollama](https://ollama.com) and Python 3 | No Python packages to install |
| **Internet** | Only for the downloads | After that, everything runs on your computer |

Measured on a Mac and in a small Linux container (2 CPUs, 4 GB). **Windows has not been tested by us yet**; its numbers come from Ollama's documentation.

**How fast to expect:** after the first question, a reply took about 0.4 s on an Apple M1 Pro laptop, and 5–15 s on the small 2-CPU Linux box (with the thread fix in Troubleshooting). The first question after starting is slower, because the model is loading: about 1.5 s on the Mac, about 26 s on the Linux box.

### Install

**macOS**

1. Download Ollama from [ollama.com](https://ollama.com), open `ollama.dmg` and drag Ollama to Applications. Open it once; it runs in the menu bar.
2. Check Python: open Terminal and type `python3 --version`. If macOS offers to install developer tools, accept, or install Python from [python.org](https://www.python.org/downloads/).

**Windows**

1. Download and run `OllamaSetup.exe` from [ollama.com](https://ollama.com). It doesn't need administrator rights and runs in the background.
2. Install Python from [python.org](https://www.python.org/downloads/). On the first screen, tick **Add python.exe to PATH**.
3. Use PowerShell for the commands below, and type `python` where they say `python3`.

**Linux**

1. Install Ollama: `curl -fsSL https://ollama.com/install.sh | sh`
2. If Ollama isn't running, start it: `sudo systemctl start ollama` (or run `ollama serve` in its own terminal).
3. Python 3 comes with most distributions. Check with `python3 --version`.

### Get the code and the model

```
git clone https://github.com/AgentBits/ai-support-assistant
cd ai-support-assistant/03-too-big-to-fit
ollama pull llama3.2
```

### Settings

From this video on, the settings have general names, so you can point the app at any model service that speaks the OpenAI-style chat format: Ollama on your computer (the default), or a provider later in the series (video 11 explains providers and keys). Set none of them and the defaults are used.

| Setting | Default | Change it when |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | The model runs somewhere else: another computer's Ollama (`http://that-computer:11434/v1`) or a provider's address |
| `LLM_MODEL` | `llama3.2` | Replies are slow or your computer has little memory: `llama3.2:1b` (run `ollama pull llama3.2:1b` first), or another model name your service offers |
| `LLM_API_KEY` | empty | Only for a provider that needs a key. Ollama doesn't |
| `TOP_PAGES` | `2` | You want to see what changes when more (or fewer) help pages go into the prompt (not shown in the video) |
| `PORT` | `8200` | Something else is already using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2) |

Videos 1 and 2 called the first two `OLLAMA_URL` and `MODEL`. Note the `/v1` at the end of `LLM_BASE_URL`.

How to set one, for example the smaller model:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `LLM_MODEL=llama3.2:1b python3 app.py` | `$env:LLM_MODEL="llama3.2:1b"; python app.py` |

### Build and run

There's nothing to build and no `pip install`: the app uses only Python's standard library.

```
python3 app.py
```

On Windows: `python app.py`.

It prints `Open http://localhost:8200`. Open that address and ask: *How long does delivery take?* The terminal prints which help pages were retrieved (`retrieved: 03-delivery-times.md, 01-returns-and-refunds.md`), and the answer comes from them.

Then ask *Do you sell gift cards?* (now answered from the gift cards page) and *How long do I have to return them?* (the whole rule, including "not worn"). To stop the app, press Ctrl+C in the terminal.

Your replies may differ by a word or two on another computer or another Ollama version.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `ollama: command not found` | Ollama isn't installed, or the terminal was open before you installed it | Install Ollama, then open a new terminal. On macOS, open the Ollama app once so it can add the command |
| `python3: command not found` (Windows) | Windows calls it `python` | Type `python app.py`. If that fails too, reinstall Python with **Add python.exe to PATH** ticked |
| The reply stays blank, and the terminal shows `Connection refused` | Ollama isn't running, or `OLLAMA_URL` points to the wrong place. The page shows no error, so check the terminal | macOS and Windows: open the Ollama app. Linux: `sudo systemctl start ollama`, or `ollama serve` in another terminal |
| `model "llama3.2" not found` | The model hasn't been downloaded | `ollama pull llama3.2` |
| `Address already in use` | Another program is using port 8200, perhaps an earlier copy of this app | Stop the other copy with Ctrl+C, or use another port: `PORT=8300 python3 app.py`, then open http://localhost:8300 |
| The first reply takes a few seconds, the rest are quick | Ollama loads the model into memory on the first question | Normal. Later replies are faster |
| Every reply is slow | The computer is short of memory or has no supported graphics chip, so the model runs slowly | Close other programs, try the smaller model (`MODEL=llama3.2:1b`), or run Ollama on a stronger computer and point `OLLAMA_URL` at it |
| The computer freezes or the reply never comes | Not enough memory for the 3B model | Use `llama3.2:1b`, which needs about 1.8 GB |
| Linux in a virtual machine or a small cloud server: every reply takes minutes | Ollama starts one worker per core of the *host*, even when your machine may only use 2. They get in each other's way (in our test, 83–216 s per reply) | Make a copy of the model limited to your cores (here 2): `printf 'FROM llama3.2\nPARAMETER num_thread 2\n' > Modelfile`, then `ollama create llama3.2-2t -f Modelfile`, and run with `MODEL=llama3.2-2t`. In our test replies dropped to 5–15 s |
| The first reply is slow again after a break | Ollama unloads the model after 5 minutes without questions | Normal. To keep it loaded longer, start Ollama with `OLLAMA_KEEP_ALIVE=1h` |
| The download stops or fails | Large download on a slow or school network | Run `ollama pull llama3.2` again; it continues where it stopped. Some school and work networks block it: try another network |
| The page doesn't open | Wrong address, or the app isn't running | Check the terminal still shows `Open http://localhost:8200` and use exactly that address in a browser on the same computer |
| My reply is different from the video | Small differences between computers and Ollama versions | Normal. Check the terminal's `retrieved:` line: the right page should be there |
| `retrieved: nothing`, and the answer is "I don't know" | None of the question's words appear in any help page | Ask with words the pages use, or raise `TOP_PAGES`. Word matching has limits; video 6 searches by meaning |
| It retrieved the wrong pages | Common words that appear in many pages (for example in a menu or footer) make every page look like a match | Keep only the page's own text in `help/`. Video 4 cleans real web pages and PDFs |
| An answer dropped a condition again | Help page wording can override the rules | Keep the rules last in the prompt, as `prompt_for` does, and keep `rules.md` condition-first |
| `Connection refused`, or a 404 from the model service | `LLM_BASE_URL` is wrong, or is missing `/v1` | Use `http://127.0.0.1:11434/v1` for Ollama on this computer |
| I changed `instructions.md` and the answers got worse | Small models are sensitive to wording. In our tests, adding "answer in your own words" made it drop the condition again | Change one line at a time and ask the same questions again. Undo with `git checkout instructions.md` |
| The answer sounds stiff, like it's reading the rule | We wrote the rule condition-first and asked for every condition; the model repeats it closely | That's the trade-off we picked: complete beats friendly. A stronger model (video 11) can do both |
| It sometimes gets an answer wrong | You raised `TEMPERATURE`. At 1.2, one of four return answers was "I don't know" | Set `TEMPERATURE` back to 0 |
| I edited a file but the answer didn't change | The app reads the files on every question, so this usually means the file wasn't saved, or you edited a copy in another folder | Save the file in `02-follow-every-rule` and ask again |
| Running it on Windows | | Use PowerShell, `python` instead of `python3`, and `$env:NAME="value"; python app.py` to change a setting |
| Running it on macOS | | Use Terminal; keep the Ollama app open in the menu bar |
| Running it on Linux | | Check Ollama with `systemctl status ollama`; see its log with `journalctl -e -u ollama` |

## New words

Context window, retrieval, RAG (plus videos 1–2's words). See [Glossary.md](Glossary.md).

Next: cleaning up messy documents.
