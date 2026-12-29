# 1. Why AI guesses

## The problem

A customer asked our support assistant how long she had to return her shoes. It said **30 days** and called that the shop's policy. The shop's rule is **14 days, and only if the shoes haven't been worn**. She sent them back on day 20 and was refused.

The shop (Blue Kite Shoes) and the customer are made up. The replies are real, from Llama 3.2 (3B) running on a laptop.

> **Hi, I bought shoes from you. How long do I have to return them?**
>
> You have **30 days** from the date of delivery to initiate a return or exchange.

**Why it said 30:** a model doesn't look anything up. It writes the most likely next token. After "You have", these were its real scores:

| Next token | Score |
|---|---|
| 30 | 79.8% |
| 14 | 15.1% |
| 7 | 2.4% |

14 was its second choice. Likely isn't the same as true. The shop's rules were never in the prompt, so the model filled the gap from its training.

## The fix

**What we could do:**

| Option | What it means | Why we did or didn't pick it |
|---|---|---|
| Use a bigger model | Same prompt, a larger model | Tried it: the 1B and 3B models both said 30 days. A model can't know a rule it was never shown, whatever its size. |
| Train the model on our rules | Fine-tune it with the shop's documents | Slow, costs money, and has to be redone every time a rule changes. Not needed yet. |
| **Put the rules in the prompt** (picked) | Add `rules.md` to what the model reads before it answers | Two lines of code, no new tools, and a rule change is just an edit to `rules.md`. This is called **grounding**. |

**The change:** in `prompt_for` in `app.py`, when the page address has `?rules=1`, the rules file is added to the prompt:

```python
if "rules" in options:
    text += "\n\nUse only these shop rules.\n" + (HERE / "rules.md").read_text(encoding="utf-8")
```

**Outcome:**

> You have **14 days** from the date of delivery to return the shoes.

The model now gives 14 a score of 100%.

**What still goes wrong** (the next videos fix these):

- **It dropped half the rule.** The reply never says "only if not worn". Video 2 fixes this.
- **Every chat carries the rules.** One help page took the prompt from 67 to 227 tokens. With 25 pages it was 4,042 tokens, and reading them took almost 8 seconds.
- **A big help centre doesn't fit.** With 30 pages (4,826 tokens), Ollama quietly cut the prompt to fit its 4,096-token default. The rules and the "you are the support assistant" line were lost, and the model said it wasn't Blue Kite's assistant at all. Video 3 starts here.

## What changed in this folder

This is the first folder. It adds:

- `app.py`: the whole assistant, with the rules option.
- `page.html`: the chat page.
- `rules.md`: the shop's rules.
- `Glossary.md`: the words this video explains.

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
cd ai-support-assistant/01-why-ai-guesses
ollama pull llama3.2
```

### Settings

Three settings can be changed without editing any code. Set none of them and the defaults are used.

| Setting | Default | Change it when |
|---|---|---|
| `MODEL` | `llama3.2` | Replies are slow or your computer has little memory: use `llama3.2:1b` (run `ollama pull llama3.2:1b` first). It's faster but less careful: with the rules, it answered "14 days… original condition, unworn, and unopened", and "unopened" isn't in our rules |
| `PORT` | `8200` | Something else is already using port 8200 |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama runs on another computer, for example a stronger one on your network |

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

It prints `Open http://localhost:8200`. Open that address and ask: *Hi, I bought shoes from you. How long do I have to return them?*

Then open http://localhost:8200/?rules=1 and ask again. That address gives the model the shop's rules. To stop the app, press Ctrl+C in the terminal.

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
| My reply is different from the video | Small differences between computers and Ollama versions | Normal. The point to check is 30 days without the rules and 14 days with them |
| Running it on Windows | | Use PowerShell, `python` instead of `python3`, and `$env:NAME="value"; python app.py` to change a setting |
| Running it on macOS | | Use Terminal; keep the Ollama app open in the menu bar |
| Running it on Linux | | Check Ollama with `systemctl status ollama`; see its log with `journalctl -e -u ollama` |

## New words

Model, training, token, prompt, grounding. See [Glossary.md](Glossary.md).

Next: making it follow every line of the rule.
