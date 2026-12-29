# 2. Follow every rule

## The problem

In video 1, giving the model our rules turned "30 days" into "14 days". But the answer left out half the rule:

> **Hi, I bought shoes from you. How long do I have to return them?**
>
> You have **14 days from the date of delivery to return the shoes.**

Nothing about "only if not worn". A customer wore her shoes once, sent them back on day 10, and was refused.

Testing more questions with video 1's prompt found a second problem. It made things up, even though the prompt said "Use only these shop rules":

> **Do you sell gift cards?** No, we do not sell gift cards at this time, **but we do offer a gift wrapping service for all orders.**
>
> **How long does delivery take?** **Delivery typically takes 3-7 business days within the UK**, and 7-14 business days for international orders.

Neither is in our rules. All replies here are real, from this series' apps running Llama 3.2 (3B).

## The fix

The fix is a better **system prompt**: the part we write once, which the model reads before every chat. We changed it in three steps and tested each one with the same questions.

| Step | What we changed | Result |
|---|---|---|
| 1. Clearer instructions | Replaced "Use only these shop rules" with: answer only from the rules; state every condition; say "I don't know" if the rules don't cover it; never add facts | Gift cards: "I don't know". But it still invented delivery times, and became too careful: "I don't know" even to worn shoes and refunds, which the rules do cover |
| 2. Few-shot examples | Added two sample answers: one "I don't know", one answered from the rules | Refunds, worn shoes, gift cards and delivery all right. "How long?" still left out "not worn" |
| 3. Condition first | Rewrote the rule: "only for shoes that have not been worn, within 14 days of delivery" | "How long?" now gives the whole rule every time |

**Options we tried and dropped:**

- "Answer in your own words": friendlier, but it dropped the condition again.
- "Talk to the customer directly": the same problem.

**Picked:** clearer instructions + two examples + condition-first rules. The system prompt is now three files, put together by `prompt_for` in `app.py`:

- `instructions.md`: what the model should do
- `rules.md`: the shop's rules, condition first
- `examples.md`: the two sample answers

**Outcome** (six questions, four runs each): **24 of 24 right**, at temperature 0 and at 0.3. The return answer:

> **Returns: only for shoes that have not been worn, within 14 days of delivery.**

It's a bit stiff, but it's the whole rule.

**Temperature** decides how often the model takes a chance on a less likely token. At 0 it always picks the most likely one. Same question, four runs each, with this folder's app:

| Temperature | "How long do I have to return them?" (4 runs) |
|---|---|
| 0 | The whole rule, 4 times out of 4 |
| 1.2 | 3 right; one "I don't know. Please contact the shop to ask." (the rules do answer it) |

On the full test (six questions, four runs each), both 0.3 (video 1's setting) and 0 got 24 of 24. Since 1.2 already went wrong once and 0 never takes a chance, **this folder uses temperature 0.**

**What still goes wrong:** our rules say nothing about delivery, so the honest fix is to give it the delivery page too. But as video 1 showed, the whole help centre doesn't fit. Video 3 sends only the page the question needs.

## What changed in this folder

Compared with `01-why-ai-guesses`:

- `instructions.md` (new): the instructions, now their own file so you can edit and test them.
- `examples.md` (new): the two few-shot examples.
- `rules.md`: the return rule rewritten condition-first.
- `app.py`: builds the system prompt from the three files, reading them on every question, so you can edit a file and ask again without restarting. The rules are always on now (no `?rules=1`). Adds the `TEMPERATURE` setting, default 0.
- `Glossary.md`: video 1's words plus system prompt, instruction, few-shot example and temperature.

The system prompt is now 222 tokens (video 1's was 106).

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
cd ai-support-assistant/02-follow-every-rule
ollama pull llama3.2
```

### Settings

Three settings can be changed without editing any code. Set none of them and the defaults are used.

| Setting | Default | Change it when |
|---|---|---|
| `MODEL` | `llama3.2` | Replies are slow or your computer has little memory: use `llama3.2:1b` (run `ollama pull llama3.2:1b` first). It's faster but less careful: with the rules, it answered "14 days… original condition, unworn, and unopened", and "unopened" isn't in our rules |
| `PORT` | `8200` | Something else is already using port 8200 |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama runs on another computer, for example a stronger one on your network |
| `TEMPERATURE` | `0` | You want to see how answers vary: try `0.3`, `0.8` (Ollama's own default) or `1.2`. At 0 the model always picks the most likely token; higher values let it take chances on less likely ones |

How to set one, for example the smaller model:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `MODEL=llama3.2:1b python3 app.py` | `$env:MODEL="llama3.2:1b"; python app.py` |

### Build and run

There's nothing to build and no `pip install`: the app uses only Python's standard library.

```
python3 app.py
```

On Windows: `python app.py`.

It prints `Open http://localhost:8200`. Open that address and ask: *Hi, I bought shoes from you. How long do I have to return them?* The answer should include "only for shoes that have not been worn".

Then ask *Do you sell gift cards?* and *How long does delivery take?* It should say "I don't know", because our rules don't cover them. To stop the app, press Ctrl+C in the terminal.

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
| My reply is different from the video | Small differences between computers and Ollama versions | Normal. The points to check: the return answer includes "not worn", and gift cards and delivery get "I don't know" |
| I changed `instructions.md` and the answers got worse | Small models are sensitive to wording. In our tests, adding "answer in your own words" made it drop the condition again | Change one line at a time and ask the same questions again. Undo with `git checkout instructions.md` |
| The answer sounds stiff, like it's reading the rule | We wrote the rule condition-first and asked for every condition; the model repeats it closely | That's the trade-off we picked: complete beats friendly. A stronger model (video 11) can do both |
| It sometimes gets an answer wrong | You raised `TEMPERATURE`. At 1.2, one of four return answers was "I don't know" | Set `TEMPERATURE` back to 0 |
| I edited a file but the answer didn't change | The app reads the files on every question, so this usually means the file wasn't saved, or you edited a copy in another folder | Save the file in `02-follow-every-rule` and ask again |
| Running it on Windows | | Use PowerShell, `python` instead of `python3`, and `$env:NAME="value"; python app.py` to change a setting |
| Running it on macOS | | Use Terminal; keep the Ollama app open in the menu bar |
| Running it on Linux | | Check Ollama with `systemctl status ollama`; see its log with `journalctl -e -u ollama` |

## New words

System prompt, instruction, few-shot example, temperature (plus video 1's: model, training, token, prompt, grounding). See [Glossary.md](Glossary.md).

Next: sending only the page the question needs.
