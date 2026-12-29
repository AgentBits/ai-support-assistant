# 4. Messy documents

## The problem

The shop gave us its real documents: 30 web pages from its help centre and one PDF, its terms of sale. We copied the text of each one the quick way (everything on the page, as a browser or PDF reader gives it) into video 3's app. A customer asked:

> **Do you offer free delivery?**
>
> Yes, we offer free delivery on orders over 50.

She ordered shoes for 55 and was charged 4 for delivery. Our delivery page says: *"Delivery within the country costs 4, whatever the size of the order."* The app had retrieved two pages about cancelling orders and insoles (`retrieved: changing-or-cancelling-an-order.md, insoles-and-orthotics.md`). Neither is about delivery, but both ended with the website's footer, an old offer we forgot to take off the website: *"Free delivery on orders over 50"*. To the model, it looked like a rule.

The shop, its pages and the customer are made up. The replies are real, from Llama 3.2 (3B) on our computer.

**What else came along with the quick copy:**

- **The menu, the cookie banner, related links, the footer, and a line of the website's code**, on every page. Asked *How do I manage my cookie settings?*, it read the banner back. That happens to be true of our website, but it came from a banner, not a help page: "You can manage your cookie settings by clicking on the "Manage settings" button on our website."
- **Tables lost their shape.** Each cell of the international delivery table landed on its own line. Asked *How much is delivery to the United States?*, it said "I don't know. Please contact the shop to ask." The 15 was there, but nothing next to it said it was a price.
- **The PDF's page header and footer landed mid-sentence**: "…on a clean floor, and / Blue Kite Shoes · Terms of sale / Page 2 of 4 · Version 2026-03 / keep the box."
- **Almost half of it wasn't content.** All 31 documents came to 9,921 tokens as copied, and 5,220 after cleaning.

## The fix

**What we could do:**

| Option | What it means | Why we did or didn't pick it |
|---|---|---|
| Clean every page by hand | Copy the text, delete the junk yourself | Slow, and it has to be done again every time the website changes |
| Use a library | [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) for web pages; [Unstructured](https://github.com/Unstructured-IO/unstructured) and [Docling](https://github.com/docling-project/docling) read many kinds of files (PDF, Word, slides, HTML) | Good and worth knowing, especially for many file types. More to install and more happening out of sight |
| **Our own small script, `ingest.py`** (picked) | Python's built-in HTML parser, plus [pypdf](https://pypi.org/project/pypdf/) for PDFs | About 120 lines and one package. Every step can be read and changed |

**The change:** a new script, `ingest.py`, turns everything in `source/` into clean text files in `docs/`:

- **Web pages:** it keeps only the text inside the page's `<article>` tag, and leaves out the header, menu, footer, related links, scripts and the cookie banner.
- **Tables:** the first row names the columns; every other row becomes one sentence that keeps the names: *"United States and Canada: Delivery after the order leaves our warehouse: 5 to 8 working days; Price: 15."*
- **PDFs:** a line that appears on every page (a header or footer) is dropped, and so are page numbers. Lines broken at the page edge are joined back into paragraphs.
- **Metadata:** each file in `docs/` starts with its title, source, type and date, above a `---` line.

`app.py` now reads `docs/` instead of `help/`, keeps each title with its text, and prints each page's source file.

**Outcome** (12 questions, the same app on both versions; ✓ = says what our help pages and terms say, and "I don't know" counts only when they don't cover the question):

| Question | Quick copy: **7 / 12** | Cleaned documents: **9 / 12** |
|---|---|---|
| How long does delivery take? | ✓ Orders leave our warehouse within 2 working days. Delivery takes 2 to 4 working days after that. | ✓ Orders leave our warehouse within 2 working days. Delivery takes 2 to 4 working days after that. |
| How long do I have to return them? (video 1's question) | ✗ You have 14 days from the date of delivery to return the shoes. | ✓ You can return shoes within 14 days of delivery, and only if they have not been worn. |
| Can I return shoes I wore once? | ✓ No, you can only return shoes that have not been worn. | ✓ No, you can only return shoes that have not been worn. |
| Do you sell gift cards? | ✓ Yes, we sell gift cards, which are sold online, sent by email, in amounts from 20 to 200. | ✓ Yes, we sell gift cards, which are sold online and sent by email, in amounts from 20 to 200. |
| Which payment methods do you take? | ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. | ✓ We accept Visa, Mastercard and American Express credit and debit cards, PayPal, Apple Pay and Google Pay. |
| Where is my parcel? | ✗ I don't know. Please contact the shop to ask. | ✗ If your order has not arrived 7 working days after the tracking email, contact us and we will look into it. |
| How long does delivery to Canada take? | ✓ Delivery to the United States and Canada takes 5 to 8 working days after the order leaves our warehouse. | ✓ Delivery to Canada takes 5 to 8 working days after the order leaves our warehouse. |
| How much is delivery to the United States? | ✗ I don't know. Please contact the shop to ask. | ✓ Delivery to the United States costs 15. |
| What happens if my parcel is lost? | ✓ If a parcel is lost, we will send a replacement or refund you in full. | ✓ If a parcel is lost, we will send a replacement or refund you in full. |
| Do you offer free delivery? | ✗ Yes, we offer free delivery on orders over 50. | ✗ I don't know. Please contact the shop to ask. |
| How do I manage my cookie settings? | ✗ You can manage your cookie settings by clicking on the "Manage settings" button on our website. | ✓ I don't know. Please contact the shop. |
| Can I return a gift card? | ✓ Gift cards cannot be returned. | ✗ I don't know. Please contact the shop to ask. |

The prompt for video 1's question went from 778 tokens to 470.

**Where is my parcel?** is ✗ in both. The cleaned version answered from the terms ("If your order has not arrived 7 working days after the tracking email, contact us and we will look into it."), which doesn't say where the parcel is or how to track it. The order-tracking page explains that, and it wasn't retrieved.

**What still goes wrong:**

- **Do you offer free delivery?** No more offer from the footer, but it didn't find the delivery page either. Three documents shared two of the question's words (`changing-or-cancelling-an-order`: offer, delivery; `returns-and-refunds` and `terms-of-sale`: free, delivery). The delivery page shared only one, "delivery", so it lost.
- **Can I return a gift card? got worse.** The quick copy answered "Gift cards cannot be returned." The cleaned version said "I don't know", although the terms of sale, which say exactly that, were in the prompt both times. One question, in one run, can flip like that.
- **Whole documents are hard to search.** The terms of sale were retrieved for 6 of the 12 questions: a long document about everything shares a word with almost any question. Video 5 cuts documents in the right place.

**How the token counts were measured:** all 31 documents joined into one prompt, counted by Ollama (`prompt_eval_count`, llama3.2).

## How it works: what the quick copy brings, parsing, and the PDF clean up

Three small scripts show what the video draws. They use the folder's own code (`ingest.py`'s parser, the app's settings), so what they print is what really happens.

**`demo_junk.py`: what came along with the quick copy.** It sorts the copied text of every web page by where it sits on the page, and asks the model's server how many tokens each part is (an empty prompt's 25 tokens taken off). With llama3.2 on Ollama (the video's run):

```
(.venv) $ python demo_junk.py
   358  the page title (in the browser tab)
  1020  header and menu
   449  cookie banner
   351  breadcrumbs
  4626  the article
   359  related links
  1019  footer
   780  website code

30 web pages: article 4626 tokens, everything else 4336 tokens
PDF: 929 tokens as copied; headers, footers and page numbers 91
```

All 31 documents joined into one prompt: **9,921** tokens as copied, **5,220** as the app reads them after cleaning (each title plus its text).

**`demo_parse.py`: the parser's walk through the tags.** It runs `ingest.py`'s own `PageText` parser on a page and prints its tags as a tree, each piece of text marked KEPT or left out, and why. The part inside `<main>` of the order-changes page:

```
(.venv) $ python demo_parse.py
...
    <main>
      <article>
        <h1>
          KEPT Changing or cancelling an order
        <p class=updated>   (left out)
            -  Updated 1 March 2026   (inside a left-out <p class=updated>)
        <p>
          KEPT If you need to make changes to your order or cancel it altogether, ple
        <p>
          KEPT To cancel an order, please provide your order number and a brief expla
        <p>
          KEPT Please note that we will not be able to make changes to an order once 
        <p>
          KEPT We appreciate your understanding and cooperation in this matter, and w
      <aside class=related>   (left out)
```

The date comes from `<meta name="updated" content="2026-03-01">` in the page's head, so the visible "Updated 1 March 2026" line is left out. Run `python demo_parse.py source/site/international-delivery.html` to see a table become sentences.

**`demo_pdf.py`: the PDF clean up, line by line.** It follows `clean_pdf()`'s steps, prints every removed line, and checks its result is exactly what `ingest.py` writes:

```
(.venv) $ python demo_pdf.py
...
70 lines kept, joined into 28 paragraphs and headings.
The most lines joined into one paragraph: 5:
    Orders leave our warehouse within 2 working days. Delivery
    within the country takes 2 to 4 working days after that. It costs 4,
    whatever the size of the order. Delivery to other countries takes
    longer, as listed on our International delivery page. We send a
    tracking link by email when your order leaves the warehouse.
same as ingest.py: True
```

## What changed in this folder

- `source/site/`: the shop's help centre as its 30 real web pages (`.html`), with menu, cookie banner, related links and footer.
- `source/pdf/terms-of-sale.pdf`: the shop's terms of sale, a 4-page PDF.
- `ingest.py` (new): reads `source/` and writes `docs/`.
- `docs/` (new, made by `ingest.py`): 31 clean text files with metadata. Run `ingest.py` again after you change anything in `source/`.
- `app.py`: reads `docs/` instead of `help/` (`load()` splits the metadata from the text).
- `requirements.txt` (new): `pypdf`, the only package.
- `help/` is gone: `docs/` replaces it.
- `demo_junk.py`, `demo_parse.py`, `demo_pdf.py` (new): the scripts behind the video's drawings (see "How it works").
- `Glossary.md`: four new words.

**How the quick copy in the video was made:** for each web page, every piece of text on it, one per line (Python's `HTMLParser`, keeping everything); for the PDF, `pypdf`'s text of each page, as it comes. Those files went into video 3's app in place of its `help/` folder.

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
cd ai-support-assistant/04-messy-documents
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

The settings are the same as in video 3. They have general names, so you can point the app at any model service that speaks the OpenAI-style chat format: Ollama on your computer (the default), or a provider later in the series (video 11 explains providers and keys). Set none of them and the defaults are used.

| Setting | Default | Change it when |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | The model runs somewhere else: another computer's Ollama (`http://that-computer:11434/v1`) or a provider's address |
| `LLM_MODEL` | `llama3.2` | Replies are slow or your computer has little memory: `llama3.2:1b` (run `ollama pull llama3.2:1b` first), or another model name your service offers |
| `LLM_API_KEY` | empty | Only for a provider that needs a key. Ollama doesn't |
| `TOP_PAGES` | `2` | You want to see what changes when more (or fewer) documents go into the prompt (not shown in the videos) |
| `PORT` | `8200` | Something else is already using port 8200 |
| `TEMPERATURE` | `0` | You want to see how answers vary (video 2) |

Note the `/v1` at the end of `LLM_BASE_URL`. This video adds no settings.

How to set one, for example the smaller model:

| macOS and Linux | Windows (PowerShell) |
|---|---|
| `LLM_MODEL=llama3.2:1b python app.py` | `$env:LLM_MODEL="llama3.2:1b"; python app.py` |

### Build and run

```
python ingest.py
python app.py
```

`ingest.py` prints one line per document (`source/site/delivery-times.html -> docs/delivery-times.md (… words)`), 31 in all. The app prints `Open http://localhost:8200`. Open that address and ask: *How much is delivery to the United States?* The terminal prints which documents were retrieved, by their source file.

Then try *Do you offer free delivery?* and *Can I return a gift card?*: the two misses that lead into video 5. To stop the app, press Ctrl+C.

**Try a change:** edit a sentence in `source/site/delivery-times.html`, run `python ingest.py` again, restart the app, and ask about it. The app only reads `docs/`, so without `ingest.py` it never sees your change.

Your replies may differ by a word or two on another computer or another Ollama version. On our computer, two runs of the same prompt once gave "I don't know. Please contact the shop to ask." and "I don't know. Please contact the shop."

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `ModuleNotFoundError: No module named 'pypdf'` | The virtual environment isn't active, or pypdf isn't installed in it | Run the `activate` line, then `pip install -r requirements.txt` |
| `error: externally-managed-environment` when you run `pip install` | Your system Python won't take packages outside a virtual environment | Make and activate the virtual environment first (above), then install |
| `The virtual environment was not created successfully` (Debian, Ubuntu) | The venv module is a separate package there | `sudo apt install python3-venv`, then `python3 -m venv .venv` again |
| `.venv\Scripts\activate` is blocked on Windows ("running scripts is disabled") | PowerShell's script policy | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again |
| `ERROR: ... requires a different Python` | pypdf needs Python 3.10 or newer | Install a newer Python and make the virtual environment again |
| The app answers from old text after you edit a page | The app reads `docs/`, not `source/` | Run `python ingest.py`, then restart the app |
| A new web page comes out empty in `docs/` | `ingest.py` keeps only what is inside `<article>`. Your page has no `<article>` tag | Put the page's content inside `<article>…</article>`, or change `PageText` to look for your site's main tag (often `<main>`) |
| A PDF comes out with joined-up headings or broken paragraphs | Every PDF is laid out differently; our rules fit our terms of sale | Look at its file in `docs/`, then adjust `clean_pdf` (the heading pattern, or the lines that end a paragraph) |
| `AttributeError: 'NoneType' object has no attribute 'group'` from `clean_pdf` | Our PDF has its date on line 2 ("version of 1 March 2026"). Yours doesn't | Change the line in `clean_pdf` that looks for the date, or set `updated` to `""` |
| A scanned PDF gives no text | A scan is a picture of text; pypdf can only read real text | Video 20 reads pictures and scans. For now, use a PDF with real text |
| Everything from video 3 (Ollama not running, model not found, port in use, slow replies) | | See the troubleshooting table in [video 3's README](../03-too-big-to-fit/README.md#troubleshooting) |

## New words

Document loader, parsing, cleaning, metadata. See [Glossary.md](Glossary.md).

Next: cutting documents in the right place.
