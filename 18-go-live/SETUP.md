# Video 18: set it up, run it, put it online

This guide takes you from an empty computer to the support assistant from video 18 running on your own machine, and then on a public web address behind a password. You don't need to have watched the earlier videos. Every command is written out in full.

> **Windows:** The Windows steps follow Windows, Python and Ollama documentation but haven't been run on a Windows machine yet. The macOS steps were all run. If a Windows step fails, please open an issue on GitHub so we can fix it for everyone ([how](#reporting-a-problem)).

**What was tested, and what wasn't.** Every macOS command below was run on a Mac (Mac Studio, macOS 27, Apple chip) on 30 December 2026, in a new empty folder, and the results you see quoted are what it printed. **Windows has not been tested yet:** the Windows steps are written from Python's, Ollama's and Git's own documentation. If something on Windows doesn't work as written, please open an issue (see [Reporting a problem](#reporting-a-problem)). Render steps come from Render's documentation (read 30 December 2026) and from our own Render service for this video; a Render screen may look a little different by the time you read this.

Contents: [1. What you need](#1-what-you-need) · [2. Install the tools](#2-install-the-tools) · [3. Get the code, the virtual environment and the models](#3-get-the-code-the-virtual-environment-and-the-models) · [4. Settings and keys](#4-settings-and-keys) · [5. Run it and see it work](#5-run-it-and-see-it-work) · [6. Run it as a service](#6-run-it-as-a-service) · [7. Put it online on Render](#7-put-it-online-on-render) · [8. When something goes wrong](#8-when-something-goes-wrong) · [9. What it costs](#9-what-it-costs) · [Reporting a problem](#reporting-a-problem)

---

## 1. What you need

### Accounts

| Account | Needed for | Cost |
|---|---|---|
| **None** | Running it on your computer with free local models (Ollama). You can stop at section 6 and never sign up for anything | Free |
| **Anthropic** (platform.claude.com) | Better answers from Claude Haiku 5.5, as in the video, on your computer and on Render. You need an **API key** ([Claude Console → API keys](https://platform.claude.com/keys/api-keys)) | Paid per use. There is no free tier: the smallest credit purchase is $5. See [section 9](#9-what-it-costs) |
| **GitHub** (github.com) | Putting it online: Render builds the app from your copy of the code on GitHub | Free |
| **Render** (render.com) | Putting it online | The free plan is enough |
| **Sarvam AI** (dashboard: indus.sarvam.ai) | Putting it online: Render has no Ollama, so the *embeddings* (the numbers that let search find pages by meaning) come from Sarvam's hosted model `embeddinggemma-2` | ₹100 of free credits for a verified new account; then ₹2 per million tokens |

An **API key** is a long secret password that a program sends to a service to prove it may use your account (and spend your money). Treat it like a bank card number.

### Which settings the code reads for keys

The app reads keys only from *environment variables* (settings a program gets from the window or service that starts it). It never reads a key from its own code.

| Variable | Read by | What it is |
|---|---|---|
| `LLM_API_KEY` | `app.py` | Your Anthropic key, sent to the chat model at `LLM_BASE_URL`. Not needed for Ollama |
| `EMBED_API_KEY` | `index.py` (also used by `app.py`) | The key for the embedding service at `EMBED_BASE_URL` (Sarvam on Render). **If you don't set it, `LLM_API_KEY` is used instead**, so set it to `none` when your embeddings come from Ollama (section 4) |
| `APP_PASSWORD` | `app.py` | Not a key, but a secret too: the password every page asks for when the app is online |

### Your computer

| | macOS (tested) | Windows |
|---|---|---|
| **System** | macOS 14 or newer (Ollama's requirement) | Windows 10 22H2 or newer, Home or Pro (Ollama's docs) |
| **Memory (RAM)** | 8 GB. The app with its re-ranker used about 1.1 GB, the local chat model about 3 GB while it answers | Same |
| **Free disk** | About 5.5 GB: virtual environment 1.4 GB, re-ranker model 1.1 GB, `llama3.2` 2.0 GB, `nomic-embed-text` 274 MB, Ollama itself about 0.6 GB (all measured on the Mac) | About 8.5 GB: the same, but Ollama asks for at least 4 GB for itself |
| **Python** | **3.12** (this folder is tested on 3.12.16) | **3.12** |
| **Ollama** | The free program that runs AI models on your own computer. Two models: `llama3.2` (chat, 2.0 GB) and `nomic-embed-text` (embeddings, 274 MB) | Same |
| **Git** | To download the code | Same |
| **Internet** | For the downloads; and while it answers, if you use Claude | Same |

---

## 2. Install the tools

You install these once per computer.

| Step | macOS *(tested)* | Windows |
|---|---|---|
| **Open a terminal** (a window where you type commands) | Open **Terminal** (Applications → Utilities) | Open **PowerShell** (Start → type `PowerShell`). Use PowerShell, not Command Prompt, for every command in this guide |
| **Homebrew** (Mac only: an installer for tools) | `/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"` then follow what it prints at the end | not needed |
| **Python 3.12** | `brew install python@3.12` | Install the **Python install manager** from the [Microsoft Store](https://apps.microsoft.com/detail/9NQ7512CXL7T) or [python.org/downloads](https://www.python.org/downloads/), then: `py install 3.12` |
| **Check Python** | `python3.12 --version` → `Python 3.12.16` | `py -V:3.12 --version` → `Python 3.12.…` |
| **Git** | `brew install git` (or use the one macOS offers) | Download **Git for Windows** from [git-scm.com/install/windows](https://git-scm.com/install/windows) and run it (the default choices are fine). Close and reopen PowerShell afterwards |
| **Ollama** | Download from [ollama.com](https://ollama.com), open `ollama.dmg`, drag Ollama to Applications, and open it once (it runs in the menu bar) | Download and run `OllamaSetup.exe` from [ollama.com](https://ollama.com). It needs no administrator rights and runs in the background |
| **Check Ollama** | `ollama --version` → `ollama version is 0.40.25` (yours may be newer) | `ollama --version` |

**Why Python 3.12 exactly?** The three packages this folder uses, and the versions pinned in `requirements.txt`, were tested on 3.12. A newer Python may not have ready-made packages for PyTorch yet, and then `pip` tries to build them and fails (section 8).

**Windows, if `python` opens the Microsoft Store** or says "not found": that's a Windows shortcut, not Python. This guide uses `py` instead, which avoids it. (Python's docs: Start → **Manage app execution aliases** controls those shortcuts.)

---

## 3. Get the code, the virtual environment and the models

### Get the code

| macOS *(tested: see the note)* | Windows |
|---|---|
| `cd ~` | `cd ~` |
| `git clone https://github.com/AgentBits/ai-support-assistant` | `git clone https://github.com/AgentBits/ai-support-assistant` |
| `cd ai-support-assistant/18-go-live` | `cd ai-support-assistant\18-go-live` |

Note: on our test Mac the code was copied in rather than cloned, because the repository was still private on the test day; every command after this one was run as written.

If there is no `18-go-live` folder, the lessons are on another branch: `git branch -r` lists them, and `git switch <branch name>` (without `origin/`) moves to one.

On Windows, paths use backslashes (`\`): `.venv\Scripts\…`, `ai-support-assistant\18-go-live`. On macOS they use forward slashes (`/`).

### Make a virtual environment and install the packages

A **virtual environment** is a private folder of Python packages for this project only (`.venv`), so nothing you install here changes the rest of your computer. You make it once; you *activate* it in every new terminal window.

| | macOS *(tested)* | Windows |
|---|---|---|
| Make it | `python3.12 -m venv .venv` | `py -V:3.12 -m venv .venv` |
| Activate it | `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| Check | `python --version` → `Python 3.12.16` | `python --version` → `Python 3.12.…` |
| Install | `pip install -r requirements.txt` | `pip install -r requirements.txt` |

After activating, the prompt starts with `(.venv)`, and `python` means this folder's Python. On the Mac, the install took 29 seconds and the `.venv` folder is 1.4 GB: `sentence-transformers` brings **PyTorch** (the library that runs the re-ranker), which is most of that.

**Windows: "running scripts is disabled on this system".** PowerShell blocks scripts like `Activate.ps1` until you allow them for your own user, once (Python's docs give this command; answer **Y** if it asks):

```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

`RemoteSigned` lets scripts on your own disk run, while scripts downloaded from the internet must be signed. If you downloaded the code as a ZIP instead of with `git clone`, Windows marks the files as downloaded; run `Get-ChildItem -Recurse | Unblock-File` in the folder once.

**Windows: turn on Python's UTF-8 mode** in each new PowerShell window before running the app:

```
$env:PYTHONUTF8 = "1"
```

Python on Windows otherwise reads and writes text files in an old Windows encoding, and this folder's pages, traces and logs are UTF-8 (Python's docs, "UTF-8 mode"). `serve.ps1` (section 6) sets it for you.

### Get the models

Ollama must be running (the menu-bar icon on the Mac; in the background on Windows).

| macOS *(tested)* | Windows |
|---|---|
| `ollama pull llama3.2` | `ollama pull llama3.2` |
| `ollama pull nomic-embed-text` | `ollama pull nomic-embed-text` |
| `ollama list` | `ollama list` |

`ollama list` should show `llama3.2:latest` (2.0 GB) and `nomic-embed-text:latest` (274 MB). The first is the chat model that writes the answers for free; the second turns text into embeddings so search can find pages by meaning. (On our test Mac both were already downloaded, so `pull` finished at once; on a new computer it downloads about 2.3 GB.)

### Build the shop's data

These three make the test shop's order system (`orders.db`), turn the shop's web pages and PDFs into text (`docs/`), and build the search index (`vectordb/`). Run them with the virtual environment active.

| macOS *(tested)* | Windows |
|---|---|
| `python orders.py` | `python orders.py` |
| `python ingest.py` | `python ingest.py` |
| `python index.py` | `python index.py` |

On the Mac they printed `orders.db: 6 orders · customers: a-patel, b-okafor, c-silva, d-mercer`, then one line per page, then `Embedded 83 chunks with nomic-embed-text in 0.88 s` and `Saved table 'chunks' in vectordb/ with 83 rows · index version 1`. Three seconds in all.

---

## 4. Settings and keys

You can skip this section if you only want the free local version: with no settings at all, the app uses Ollama for everything.

### The `.env` file

The settings and keys go in a file called `.env` in the `18-go-live` folder. It is a plain text file with one `NAME=value` per line.

| | macOS *(tested)* | Windows |
|---|---|---|
| Make it (on the Mac, readable only by you) | `touch .env` then `chmod 600 .env` *(tested)* | `New-Item .env -ItemType File` |
| Open it to edit | `nano .env` (type the lines; `Ctrl+O`, `Enter` to save, `Ctrl+X` to leave) *(the editing itself untested)* | `notepad .env` |

To use **Claude Haiku 5.5** for the answers (as in the video), with the embeddings still on Ollama, put these six lines in it, with your own key on the last line:

```
LLM_BASE_URL=https://api.anthropic.com/v1
LLM_MODEL=claude-haiku-5-5
TEMPERATURE=none
EMBED_BASE_URL=http://127.0.0.1:11434/v1
EMBED_API_KEY=none
LLM_API_KEY=paste-your-anthropic-key-here
```

| Line | What it does (from the code) |
|---|---|
| `LLM_BASE_URL` | Where the chat model is. Default `http://127.0.0.1:11434/v1`, which is Ollama on your own computer. Anthropic's address speaks the same "OpenAI-style" language, so nothing else changes |
| `LLM_MODEL` | Which chat model. Default `llama3.2` |
| `TEMPERATURE` | The app sends `temperature: 0` by default. Claude Haiku 5.5 rejects any temperature (HTTP 400), so `none` leaves it out of the request |
| `EMBED_BASE_URL` | Where the embedding model is. Without this line, embeddings would go to `LLM_BASE_URL` (Anthropic), which has no embedding model |
| `EMBED_API_KEY` | `none` keeps your Anthropic key from being sent to Ollama (without this line the embedding calls would carry `LLM_API_KEY`). Ollama ignores the word `none` |
| `LLM_API_KEY` | Your Anthropic key. Never put it anywhere else |

Every other setting (`PORT`, `RERANK`, `CACHE`, …) and what it does is in the [README's Settings table](README.md#settings).

**Save it as plain text, named exactly `.env`.** In Notepad, check that it didn't become `.env.txt`.

### Keep keys out of Git

Git is what uploads code to GitHub, and anything in a GitHub repository can end up public. This folder's `.gitignore` file already lists `.env`, `.venv/`, `traces/`, `vectordb/` and `orders.db`, so Git never offers to upload them. To check (tested):

```
git check-ignore -v .env
```

It should print `18-go-live/.gitignore:6:.env	.env`. If it prints nothing, **don't commit**: the file isn't ignored. And never paste a key into `app.py`, `serve.sh`, the README, a screenshot or a chat.

### Where keys go on Render

Not in any file. On Render, each setting is typed into the service's **Environment** page ([section 7](#7-put-it-online-on-render), step 4). Render keeps them out of your repository.

---

## 5. Run it and see it work

### Start it

The app reads settings from its environment, not from `.env` directly. These lines load `.env` into the terminal window and then start the app. (Without a `.env`, just run `python app.py`.)

| macOS *(tested)* | Windows |
|---|---|
| `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| `set -a; source .env; set +a` | `Get-Content .env \| ForEach-Object { if ($_ -match '^\s*([A-Za-z_]\w*)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim().Trim('"')) } }` |
| | `$env:PYTHONUTF8 = "1"` |
| `python app.py` | `python app.py` |

The first start downloads the re-ranker model (1.1 GB, once) and prints a warning about `HF_TOKEN`: that's Hugging Face, where the model comes from, saying downloads without an account are slower. You can ignore it. On the Mac, the first start took 34 seconds with the download; later starts 3 to 11 seconds. Then it prints, among other lines:

```
Answer model: claude-haiku-5-5 · citations: on · temperature: not sent
Ready in 3.3 s
Password: off (APP_PASSWORD not set)
Open http://localhost:8200
```

(With no `.env`: `Answer model: llama3.2 · citations: on · temperature: 0`.)

**To stop it:** press `Ctrl+C` in that window.

### Ask a first question

Open **http://localhost:8200** in your browser.

1. Ask: *How long do I have to return shoes?* On the Mac (with `llama3.2`, free): "You can return shoes within 14 days of delivery, and only if they have not been worn. [1][2][3][5]", with the pages it used under the reply.
2. Type `a-patel` in **Signed in as** (top right) and ask *Has order 1042 been sent yet?* With Claude, on the Mac (the wording changes a little each time): "Order 1042 has shipped with Swiftpost on 28 December 2026 and is expected to arrive on 30 December 2026. [T]". The terminal shows `tool call: look_up_order({"order_id": "1042"})`: the model looked the order up. (With `llama3.2` the tool answers are often poor; see the README.)
3. Click 👍 or 👎 under a reply.

### Where the traces and the feedback land

Everything is in the `traces` folder next to `app.py` (set `TRACE_DIR` for another one):

| File | What's in it |
|---|---|
| `traces/traces.jsonl` | One line per question: every step, how long it took, the tokens and the cost |
| `traces/feedback.jsonl` | One line per 👍/👎, with the reply's trace id |
| `traces/app.log` | The app's printout, when it runs as a service (section 6) |

To look at them: open **http://localhost:8200/traces** and click a question's id for its timeline. Or in a terminal (with the virtual environment active):

```
python trace.py show <trace id>
python trace.py down
```

`show` printed, for the first question above: `total 2.36 s · first words 2.16 s · 3 model calls · 3497 + 50 tokens · $0.00037`. That cost is what Claude Haiku would have charged; with Ollama you pay nothing. Set `PRICE_IN=0` and `PRICE_OUT=0` to make the traces say $0 for a free model. `down` lists every 👎 with the step that most likely caused it.

---

## 6. Run it as a service

"As a service" means it runs in the background, without a terminal window open, and starts itself again if it crashes. Both scripts build `orders.db` and the index only if they're missing, read your keys from `.env`, never print them, and keep listening on `127.0.0.1` (only your computer can reach it).

| | macOS *(tested)* | Windows |
|---|---|---|
| Start | `bash serve.sh start` | `.\serve.ps1 start` |
| Is it ready? | `bash serve.sh status` | `.\serve.ps1 status` |
| Restart (keeps the index and traces) | `bash serve.sh restart` | `.\serve.ps1 restart` |
| Stop | `bash serve.sh stop` | `.\serve.ps1 stop` |
| Its printout | `tail -f traces/app.log` | `Get-Content traces\app.log -Wait` |

You don't need to activate the virtual environment first: the scripts use `.venv` themselves (set `PY` for another Python). What it printed on the Mac:

```
$ bash serve.sh start
ready after 4 s: {"ok": true, "chunks": 83, "index_version": 2, "orders": 6, "traces": 2, "feedback": 1, "pid": 98680, "up_s": 3.8, "model": "claude-haiku-5-5"}
$ bash serve.sh start
already running (keeper 98676)
$ bash serve.sh stop
stopped
```

We also stopped the app by force (`kill -9`) to act out a crash: it was answering again 5 seconds later, and `traces/app.log` said `app stopped (exit 137): starting it again in 2 s`.

**`serve.ps1`** is the Windows twin of `serve.sh`: the same commands, files (`traces\run\keeper.pid`, `traces\run\app.pid`, `traces\app.log`) and messages. It works in Windows PowerShell 5.1 (built into Windows 10 and 11) or PowerShell 7. It has **not been run on Windows yet**, and we couldn't even check that it parses (there was no PowerShell on our test Mac). Two differences from the Mac: Windows can't hold an empty setting, so `NAME=` with nothing after it in `.env` removes `NAME` instead (that's why this guide uses `none`, never an empty value); and stopping is immediate (`taskkill`), as Windows has no gentle stop for a program with no window.

The index is built with the settings in your terminal, not the ones in `.env`. That's fine with this guide's `.env` (embeddings on Ollama, the default). If you change the embedding settings, run `python index.py` yourself with them first.

---

## 7. Put it online on Render

Render runs your app on its own computers and gives it a web address. Render's free plan is enough for a demo. **Use made-up data only**, as this series does: the test shop, its orders and its customers are invented.

### What's different on Render's free plan

From Render's docs (render.com/docs/free, read 30 December 2026):

| Free plan | What it means for this app |
|---|---|
| **0.1 CPU and 512 MB of memory** | The re-ranker (PyTorch) doesn't fit, so the app runs with **`RERANK=none`**: no re-ranking, and no PyTorch to install. On our 56 test questions with Claude Haiku 5.5 it cost one right answer with Ollama's embeddings (54 → 53) and none with Sarvam's (53 and 53). On the Mac, the app used 157 MB this way |
| **Sleeps after 15 minutes with no visits** | The next visit wakes it, which "takes about one minute"; the browser shows a loading page meanwhile. Then the start command builds the index again |
| **Files are lost when it restarts, redeploys or sleeps** (no disk on the free plan) | `traces/`, the feedback and any change to `orders.db` are gone after every sleep. Fine for a demo; a real shop would need a paid plan with a disk |
| **Render may restart it at any time** | Same as above |
| **750 free hours a month** per workspace; sleeping doesn't count | One demo service can stay up all month |
| **No shell** (you can't log in to it) | You see it only through its logs and its web pages |

### Step 1. Your own copy of the code on GitHub

Render builds from a GitHub repository you own. Sign in to GitHub, open **github.com/AgentBits/ai-support-assistant**, click **Fork** (top right), choose your account as the **Owner**, untick **Copy the DEFAULT branch only** (so the branch with `18-go-live` comes too) and click **Create fork**.

### Step 2. A web service

1. Sign up at **render.com** and open the **Dashboard**.
2. Click **New → Web Service**.
3. Choose **Git Provider** and connect your GitHub account (Render installs its GitHub app; you can give it only your fork). If your repository isn't in the list, open github.com/apps/render/installations/new, check **Repository access**, and add it.
4. Pick your fork. Fill in the form:

| Field | Value | Why |
|---|---|---|
| **Name** | anything, e.g. `my-support-demo` | It becomes part of the address: `https://my-support-demo.onrender.com` |
| **Region** | the one nearest you | Where it runs |
| **Branch** | the branch with the `18-go-live` folder | What it builds |
| **Root Directory** | `18-go-live` | The repository has 20 lessons; Render runs the commands below inside this folder. (If you don't see this field while creating the service, set it afterwards: the service's **Settings → Build → Edit**) |
| **Language** | `Python 3` | |
| **Build Command** | `pip install pypdf==7.4.2 lancedb==0.42.1` | Only what the app needs with `RERANK=none`. No PyTorch: 393 MB instead of 1.4 GB (measured on the Mac), and it fits the free plan. Took 6 s on the Mac |
| **Start Command** | `python orders.py && python ingest.py && python index.py && python app.py` | Builds the data and the index, then starts the app. At start your settings are certainly there, so the index is built with Sarvam's embeddings. Each wake from sleep runs it again (about 6 s of embedding calls) |
| **Instance Type** / compute plan | **Free** | |

### Step 3. Settings (Environment Variables)

Under **Advanced** on the same form (or later: the service → **Environment** → **Add variable**), add each of these. Type the value only, without quotes.

| Key | Value | Why |
|---|---|---|
| `HOST` | `0.0.0.0` | Render can only reach an app listening on every address (`0.0.0.0`). The app's default, `127.0.0.1`, is for your own computer |
| `APP_PASSWORD` | a long password of your own | **Every page asks for it** (see below). Without it, anyone who finds the address can spend your API keys. With `HOST` not `127.0.0.1` and no password, the app prints a WARNING when it starts |
| `RERANK` | `none` | The re-ranker doesn't fit in 512 MB |
| `LLM_BASE_URL` | `https://api.anthropic.com/v1` | The chat model: Claude |
| `LLM_MODEL` | `claude-haiku-5-5` | |
| `LLM_API_KEY` | your Anthropic key | Secret: only here |
| `TEMPERATURE` | `none` | Claude Haiku 5.5 rejects a temperature (HTTP 400); `none` leaves it out |
| `EMBED_BASE_URL` | `https://api.sarvam.ai/v2` | The embeddings, from Sarvam (Ollama isn't on Render) |
| `EMBED_MODEL` | `embeddinggemma-2` | 768 numbers per text |
| `EMBED_API_KEY` | your Sarvam key | Secret, like the Anthropic key |
| `EMBED_DOC_PREFIX` | `title: none \| text: ` (with the space at the end) | This model wants these words in front of each page… |
| `EMBED_QUERY_PREFIX` | `task: search result \| query: ` (with the space at the end) | …and these in front of each question (Sarvam's docs) |
| `CACHE_THRESHOLD` | `0.97` | How alike two questions must be to share an answer. Measured for these embeddings: at 0.95, *Can I return shoes?* would get the answer to *Can I return shoes I wore once?* |
| `PYTHON_VERSION` | `3.12.16` | The Python this folder is tested on. Render's default for new services is 3.14.10, and this setting must be a full version (three numbers) |
| `PORT` | **don't add it** | Render sets it (10000 by default) and the app reads it |

### Step 4. Health check

Under **Advanced** (or later: **Settings → Health Checks → Edit**), set the health check path to **`/health`**. Render calls it to see whether the app is up. Without the password, `/health` answers only `{"ok": true}` (or `{"ok": false}` with an error code while it's still loading), so Render can check it while everything else stays locked.

### Step 5. Deploy and open it

Click **Deploy web service**. Watch the deploy's log until it shows these lines (from a test on the Mac with exactly these settings):

```
Embedded 83 chunks with embeddinggemma-2 in 5.56 s
Answer model: claude-haiku-5-5 · citations: on · temperature: not sent
Password: on (APP_PASSWORD set; every page asks for it, /health without it says only ready or not)
```

Open `https://<your-service-name>.onrender.com`. The browser asks for a user name and password: **type anything as the user name**, and your `APP_PASSWORD` as the password. (This is the browser's own login box: HTTP "basic authentication". The app checks only the password.) Without it, or with a wrong one, you get `401` and "This demo needs its password." — on the chat page, `/traces`, questions and feedback alike.

What our own Render service (free plan, these settings) answered on 29 December 2026: *Is the KL-4710 waterproof?* → "No, the Harbour Boot (product code KL-4710) is listed as not waterproof. [1]" in 4.5 s.

### Logs, redeploying, taking it down

- **Logs:** the service → **Logs** (search it, or **Live tail** to watch). A failed deploy's log is on the **Deploys** page; click that deploy. Logs are kept 7 days on the free (Hobby) workspace.
- **Redeploy:** pushing a change to your branch deploys it again automatically (Settings → **Auto-Deploy**: *On Commit*). By hand: **Deploys → Manual Deploy → Deploy latest commit**. After changing a setting on the Environment page, choose **Save and deploy**. If a deploy fails, the previous version keeps running.
- **Take it down when you're done:** the service → **Settings** → at the bottom of the page, **Delete Web Service**, and confirm. Until you do, anyone with the address *and* the password can use your keys. Also delete the Anthropic and Sarvam keys you made for it, in their own dashboards, if you won't use them again.

---

## 8. When something goes wrong

Find the step you were on. "Mac" lines were seen on our test Mac; "Windows" lines come from the tools' documentation.

### Installing (sections 2 and 3)

| What you see | Why | What to do |
|---|---|---|
| Mac: `zsh: command not found: python3.12` | Python 3.12 isn't installed, or Homebrew isn't on your PATH | `brew install python@3.12`. If `brew` isn't found either, run the two lines Homebrew printed at the end of its install, and open a new Terminal |
| Windows: `py` not found, or `python` opens the Microsoft Store | The Python install manager isn't installed, or Windows' shortcut is in the way | Install the Python install manager (section 2), close and reopen PowerShell, use `py`. Python's docs: Start → **Manage app execution aliases** |
| Windows: `py` gives a "can't open file" error | An old "Python launcher" is installed and takes over `py` | Start → **Installed apps** → find "Python launcher" → Uninstall (Python's docs) |
| Windows: `Activate.ps1 cannot be loaded because running scripts is disabled on this system` | PowerShell's script setting | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, then activate again |
| The prompt doesn't start with `(.venv)` | The virtual environment isn't active in this window | Run the activate line again (every new window needs it) |
| `pip install` prints `error: subprocess-exited-with-error` or "Failed building wheel", or `No matching distribution found for torch` | No ready-made package for your Python version or computer, so pip tried to build one and failed. Usually a Python other than 3.12 | `python --version` must say 3.12. If not: delete the `.venv` folder, make it again with Python 3.12 (section 3), install again. Still stuck: see [pytorch.org](https://pytorch.org/get-started/locally/) for your computer |
| `ModuleNotFoundError: No module named 'lancedb'` (or `pypdf`, `sentence_transformers`) | The virtual environment isn't active, or the install didn't finish | Activate it, then `pip install -r requirements.txt` again |
| `git` not found | Git isn't installed | Section 2; on Windows reopen PowerShell after installing |

### Ollama and the models (sections 3 and 5)

| What you see | Why | What to do |
|---|---|---|
| `index.py` ends with `urllib.error.URLError: <urlopen error [Errno 61] Connection refused>` (Mac) | Ollama isn't running | Open the Ollama app (Mac: menu-bar icon; Windows: it starts in the background, or open Ollama from Start). Check: `ollama list` |
| `index.py` ends with `urllib.error.HTTPError: HTTP Error 404: Not Found` | The embedding model isn't downloaded | `ollama pull nomic-embed-text` |
| Every reply is "Sorry, the assistant can't answer right now. Please try again." | The chat model couldn't be reached. The terminal shows why, in a line starting with `error:` | `error: URLError(ConnectionRefusedError(61, 'Connection refused'))`: Ollama isn't running. `error: HTTP 404 Not Found: {"error":{"message":"model 'llama3.2' not found"…`: run `ollama pull llama3.2` |

### Keys and settings (sections 4 and 5)

| What you see | Why | What to do |
|---|---|---|
| "Sorry, the assistant can't answer right now…" and `error: HTTP 401 Unauthorized: … "Invalid Anthropic API Key"` | No key, a wrong key, or `.env` wasn't loaded in this window | Check the `LLM_API_KEY=` line (no spaces, no quotes needed); load `.env` again (section 5) and restart the app |
| `error: HTTP 400 Bad Request: … "temperature" is deprecated for this model` | `TEMPERATURE=none` is missing | Add it to `.env` (or Render's Environment page) |
| The start log says `Answer model: llama3.2` though you made a `.env` | `.env` wasn't loaded (with `python app.py` you load it yourself) | Run the load line from section 5 in the same window, or use the service scripts (section 6), which load it for you |
| Windows: a setting you left empty (`NAME=`) seems to be ignored | Windows can't hold an empty setting; it's removed instead | Use `none` where this guide does |

### Running (sections 5 and 6)

| What you see | Why | What to do |
|---|---|---|
| `OSError: [Errno 48] Address already in use` (Mac; Windows shows a similar "address" error) | Something is already using port 8200, often the app itself, still running in another window or as a service | Stop the other one (`Ctrl+C` there, or `bash serve.sh stop` / `.\serve.ps1 stop`). To see what holds the port: Mac `lsof -nP -iTCP:8200 -sTCP:LISTEN`; Windows `Get-NetTCPConnection -LocalPort 8200`. Or start on another port: `PORT=8300 python app.py` (Mac) / `$env:PORT="8300"; python app.py` (Windows) |
| `serve.sh start` says `it stopped: see traces/app.log` | The app couldn't start | Read the last lines of `traces/app.log`; usually no `.venv`, or the port is in use |
| `serve.ps1 start` says `no Python at .venv\Scripts\python.exe` | The virtual environment isn't made | Section 3 |
| `/health` gives 503 for a while | It's still loading (the first start downloads the re-ranker) | Wait; the scripts wait for you |
| A `Warning: You are sending unauthenticated requests to the HF Hub` line | Hugging Face, where the re-ranker comes from | Ignore it |
| Windows: `UnicodeDecodeError` or `UnicodeEncodeError` | Python's old Windows text encoding | `$env:PYTHONUTF8 = "1"` before `python app.py` (`serve.ps1` sets it) |

### Render (section 7)

| What you see | Why | What to do |
|---|---|---|
| The deploy fails; the log says `ModuleNotFoundError` | The build command is missing a package | Use the build command exactly as in step 2, with `RERANK=none` set (otherwise the app wants `sentence_transformers`) |
| The deploy fails; `Exited with status 1` after `orders.py`, `ingest.py` or `index.py` | Usually the Root Directory isn't `18-go-live`, so the files aren't found; or the Sarvam settings are wrong (`index.py` stops with an `HTTPError`) | Settings → Build: Root Directory `18-go-live`. Check `EMBED_BASE_URL`, `EMBED_MODEL` and `EMBED_API_KEY` |
| The log says `Port scan timeout reached` | The app isn't listening where Render looks | `HOST` must be `0.0.0.0`; don't set `PORT` |
| `Out of memory` | `RERANK` isn't `none`, so it loads the re-ranker | Set `RERANK=none` |
| A Python version error (`requires Python >= …`) or a different Python in the log | `PYTHON_VERSION` missing or not a full version | `PYTHON_VERSION` = `3.12.16` (three numbers) |
| The browser keeps asking for the password, or shows `401` "This demo needs its password." | Wrong password, or a typo in `APP_PASSWORD` (spaces count) | Any user name; the password exactly as on the Environment page. To change it: edit it there → **Save and deploy** |
| No password box at all, and the log says `WARNING: listening on 0.0.0.0 with no password` | `APP_PASSWORD` isn't set | Add it now, then **Save and deploy** |
| The first visit takes about a minute | It was asleep (15 minutes with no visits) | Normal on the free plan; it then rebuilds the index |
| `/traces` is empty again, the feedback is gone | It slept, restarted or was deployed again: the free plan keeps no files | Normal on the free plan |
| Replies are "Sorry, the assistant can't answer right now…" | A key or model setting | Open **Logs** and find the `error:` line, then see "Keys and settings" above |

For anything about the answers themselves (guards, cache, tools), see the [README's Troubleshooting](README.md#troubleshooting).

---

## 9. What it costs

**Free:** Ollama and its models; running everything on your own computer with `llama3.2` (no account, no key, $0); GitHub; Render's free plan (750 hours a month per workspace); Sarvam's ₹100 starting credit.

**Paid, per use:** Claude Haiku 5.5 costs **$0.10 per million tokens in, $0.50 per million out** (Anthropic's pricing page, 30 December 2026, for prompts up to 100,000 tokens). A *token* is a piece of a word; the first question in section 5 sent 3,497 tokens in and got 50 back, over three model calls. Sarvam's `embeddinggemma-2` costs **₹2 per million tokens** in (Sarvam's pricing page).

What we measured (each trace adds up its own tokens × those prices):

| What | Cost | Measured |
|---|---|---|
| One question about an order, with Claude, on the Mac (4 model calls) | $0.00093 | 30 December 2026, for this guide |
| *Do you recycle old shoes?* with Claude and Sarvam embeddings (the Render settings, run on the Mac) | $0.00048 | 30 December 2026, for this guide |
| Three questions on our live Render service (free plan) | $0.0016513 | 29 December 2026 |
| A 56-question test run with Claude Haiku 5.5 | $0.023 to $0.025 (ten runs) | 29 December 2026 |
| All of video 18's first round of tests (13 runs) | $0.12717 | 29 December 2026 |
| Building the index once with Sarvam (83 chunks, about 7,300 to 7,800 tokens) | about ₹0.015 | 29 December 2026 (tokens counted, × ₹2 per million) |
| A question answered from the cache | $0 (no model call) | 29 December 2026, on Render |

So a demo that a few people try costs well under a cent per question. **Set a spending limit** in your Anthropic account, and take the Render service down when you've finished (section 7).

---

## Reporting a problem

If a step doesn't work, especially a Windows step, please tell us so we can fix it for everyone.

**Where:** open an issue on the repository's **Issues** tab: https://github.com/AgentBits/ai-support-assistant/issues (click **New issue**).

**What to include:**
- your system: the Windows version (Settings → System → About), or the macOS version;
- your Python version: run `py --version` on Windows, or `python3 --version` on a Mac, and copy what it prints;
- which step of this guide (for example "section 3, installing the packages") and the exact command you ran;
- the full error text, copied from the terminal, not a summary or a screenshot of part of it.

> **Never paste an API key or your `.env` file into an issue.** Issues are public. Before you paste an error, read it and cut out anything that looks like a key (for example a long string starting `sk-`), and replace it with `[removed]`. If you think a key was shown anywhere, delete it in your provider's dashboard and make a new one.

