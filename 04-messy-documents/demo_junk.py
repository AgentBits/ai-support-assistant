"""What does a quick copy of our documents bring along? Counts the tokens of each part of every web page, and of the PDF.

The quick copy takes every piece of text in a saved web page (the way video 3's website test did), and the PDF's
text exactly as a PDF reader gives it. This script sorts that text by where it sits on the page (menu, cookie banner,
article, footer, ...) and asks the model's server how many tokens each part is. Uses the same LLM_* settings as app.py.
Run it with:  python3 demo_junk.py            (the PDF part needs pypdf: see README, "Install")
              python3 demo_junk.py out.json   (also saves the numbers)
"""
import json
import pathlib
import re
import sys
import urllib.request
from collections import Counter
from html.parser import HTMLParser

import app

HERE = pathlib.Path(__file__).parent
# Where a piece of text sits: the first of these that it is inside of.
PARTS = [("title", "the page title (in the browser tab)"), ("header", "header and menu"),
         ("cookie", "cookie banner"), ("breadcrumbs", "breadcrumbs"), ("article", "the article"),
         ("aside", "related links"), ("footer", "footer"), ("script", "website code")]


class Parts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.text = [], {key: [] for key, _ in PARTS}

    def part_of(self, tag, attrs):
        cls = dict(attrs).get("class", "") or ""
        if tag in ("title", "header", "article", "aside", "footer", "script"):
            return tag
        if "cookie" in cls:
            return "cookie"
        if "breadcrumbs" in cls:
            return "breadcrumbs"
        return None

    def handle_starttag(self, tag, attrs):
        self.stack.append((tag, self.part_of(tag, attrs)))

    def handle_endtag(self, tag):
        while self.stack:
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data):
        if data.strip():
            part = next((p for _, p in self.stack if p), "other")
            self.text.setdefault(part, []).append(" ".join(data.split()))


def tokens(text):
    body = {"model": app.LLM_MODEL, "max_tokens": 1, "temperature": 0,
            "messages": [{"role": "system", "content": text}, {"role": "user", "content": ""}]}
    headers = {"Content-Type": "application/json"}
    if app.LLM_API_KEY:
        headers["Authorization"] = "Bearer " + app.LLM_API_KEY
    request = urllib.request.Request(app.LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=300) as reply:
        return json.load(reply)["usage"]["prompt_tokens"]


if __name__ == "__main__":
    empty = tokens("")
    count = lambda texts: tokens("\n\n".join(texts)) - empty
    pages = {}
    for path in sorted((HERE / "source/site").glob("*.html")):
        p = Parts()
        p.feed(path.read_text(encoding="utf-8"))
        pages[path.name] = {k: "\n".join(v) for k, v in p.text.items() if v}
    web = {key: count([pg[key] for pg in pages.values() if key in pg]) for key, _ in PARTS}
    out = {"model": app.LLM_MODEL, "empty_prompt": empty, "web_pages": len(pages),
           "web_parts": web, "web_parts_names": dict(PARTS)}
    one = "changing-or-cancelling-an-order.html"
    out["example_page"] = {"name": one, "parts": {k: v for k, v in pages[one].items()},
                           "tokens": {k: count([v]) for k, v in pages[one].items()}}
    try:
        from pypdf import PdfReader
        pdf = [pg.extract_text() for pg in PdfReader(HERE / "source/pdf/terms-of-sale.pdf").pages]
        lines = [pg.split("\n") for pg in pdf]
        seen = Counter(l for pg in lines for l in set(pg))
        every = {l for l, n in seen.items() if n == len(lines)}
        repeated = [l for pg in lines for l in pg if l in every or re.match(r"^Page \d+ of \d+", l)]
        content = [l for pg in lines for l in pg if l.strip() and l not in every and not re.match(r"^Page \d+ of \d+", l)]
        out["pdf"] = {"quick_copy": count(["\n".join(pdf)]), "headers_footers_page_numbers": count(["\n".join(repeated)]),
                      "content_lines": count(["\n".join(content)]), "repeated_lines": sorted(set(repeated))}
    except ImportError:
        print("(pypdf not installed: skipping the PDF)")
    for key, name in PARTS:
        print(f"{web[key]:6}  {name}")
    article = web["article"]
    rest = sum(web.values()) - article
    print(f"\n{len(pages)} web pages: article {article} tokens, everything else {rest} tokens")
    if "pdf" in out:
        print(f"PDF: {out['pdf']['quick_copy']} tokens as copied; headers, footers and page numbers "
              f"{out['pdf']['headers_footers_page_numbers']}")
    if len(sys.argv) > 1:
        json.dump(out, open(sys.argv[1], "w"), indent=1)
