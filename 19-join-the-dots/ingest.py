"""Turn the shop's real documents (web pages and PDFs in source/) into clean text files in docs/.

For each document it keeps only the content a customer would read, and writes it with a little metadata
(title, source, type, updated). The app searches docs/, never the raw files.
Run it with:  python3 ingest.py      (PDFs need the pypdf package: see README, "Install")
Then python3 index.py updates the search index with only what changed (video 13).
Together they are the ingestion pipeline: source/ -> docs/ -> the index.
Video 14: each document also gets an audience, who may see it: "everyone" (the shop's pages), or "customer:<id>"
for one customer's note. A page can say it in <meta name="audience" content="...">; a note in source/orders/
without one belongs to the customer it names ("Order 1042 for A. Patel: ..." -> customer:a-patel).
Video 15: text a shopper can't see (display:none, hidden, white or 0-1px text) is logged as "hidden text", so a person
can check it: it is still kept, like any text. HTML comments were always dropped (the parser never keeps them).
Each document also gets an owner: "shop" (the shop's pages, PDFs and order notes), or "community" for a page in
source/community/ (posted by others: reviews, a forum, a partner). The app trusts only the shop's word (TRUST).
Video 19: a picture (a page's <img>, or an image file in source/) and a PDF with no text in it (a scan) are listed in the
output as "not read": this pipeline only keeps text, so nothing in them is indexed. (Before, a scanned PDF stopped ingest.)
"""
import pathlib
import re
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser

HERE = pathlib.Path(__file__).parent
SOURCE, DOCS = HERE / "source", HERE / "docs"
# Parts of a web page a customer doesn't read: menus, footers, related links, code.
NOT_CONTENT = {"header", "nav", "footer", "aside", "script", "style", "button"}
# Video 15: styles that hide text from a shopper: not shown, invisible, white, or 0-1 px.
HIDING = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|color\s*:\s*(#fff\b|#ffffff|white)|font-size\s*:\s*[01](px)?\b", re.I)


class PageText(HTMLParser):
    """Keeps the text inside <article>, leaving out menus, banners and footers. A table row becomes a sentence."""

    def __init__(self):
        super().__init__()
        self.title, self.updated, self.audience, self.lines = "", "", "", []
        self.in_article, self.row, self.cell, self.header = False, None, None, []
        self.skipping = []   # the tags we are inside of and leaving out
        self.hiding, self.hidden = [], []   # video 15: the hiding tags we are inside of, and the hidden text found
        self.images = []   # video 19: pictures in the article (their file and alt text): not read

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "updated":
            self.updated = attrs["content"]
        if tag == "meta" and attrs.get("name") == "audience":
            self.audience = attrs["content"]
        if tag == "article":
            self.in_article = True
        if tag == "img" and self.in_article:
            self.images.append((attrs.get("src", ""), attrs.get("alt", "")))
        cookie_banner = "cookie" in attrs.get("class", "")
        if tag in NOT_CONTENT or cookie_banner or attrs.get("class") == "updated":
            self.skipping.append(tag)
        if tag == "tr":
            self.row = []
        if tag in ("td", "th"):
            self.cell = []
        if "hidden" in attrs or attrs.get("aria-hidden") == "true" or HIDING.search(attrs.get("style") or ""):
            self.hiding.append(tag)

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        if tag == "tr":
            if not self.header:
                self.header = self.row   # the first row names the columns
            else:   # every other row becomes one sentence that keeps the column names: "Price: 15"
                cells = [f"{name}: {value}" for name, value in zip(self.header[1:], self.row[1:])]
                self.lines.append(self.row[0] + ": " + "; ".join(cells) + ".")
            self.row = None
        if tag == "table":
            self.header = []
        if self.skipping and tag == self.skipping[-1]:
            self.skipping.pop()
        if tag == "article":
            self.in_article = False
        if self.hiding and tag == self.hiding[-1]:
            self.hiding.pop()

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        elif self.in_article and not self.skipping and data.strip():
            text = " ".join(data.split())
            if self.hiding:
                self.hidden.append(text)
            if self.lasttag == "h1":
                self.title = text
            elif self.lasttag in ("h2", "h3"):
                self.lines.append("## " + text)   # a heading: where a chunk can start
            else:
                self.lines.append(text)


def clean_web_page(path):
    page = PageText()
    page.feed(path.read_text(encoding="utf-8"))
    for text in page.hidden:
        print(f"hidden text: {path.relative_to(HERE)}: {text!r}")
    for src, alt in page.images:
        print(f"not read: {path.relative_to(HERE)} shows a picture, {src} (alt text {alt!r}): only the page's text is kept")
    return page.title, page.updated, "\n".join(page.lines), page.audience


def clean_pdf(path):
    from pypdf import PdfReader   # only needed for PDFs
    pages = [page.extract_text().split("\n") for page in PdfReader(path).pages]
    if not "".join("".join(p) for p in pages).strip():   # video 19: a scan: pictures of pages, no text
        return None
    # A line that appears on every page is a header or footer, and "Page 2 of 4" is a page number.
    counts = Counter(line for page in pages for line in set(page))
    on_every_page = {line for line, n in counts.items() if n == len(pages)}
    lines = [l.strip() for page in pages for l in page
             if l.strip() and l not in on_every_page and not re.match(r"^Page \d+ of \d+", l)]
    found = re.search(r"\d{1,2} \w+ \d{4}", lines[1]).group(0)   # "version of 1 March 2026"
    title, updated = lines[0], datetime.strptime(found, "%d %B %Y").strftime("%Y-%m-%d")
    # A PDF breaks lines at the edge of the page: join them back into paragraphs.
    # A short line like "5. Returns and refunds" is a section heading ("200. They are..." is not).
    paragraphs, current = [], ""
    for line in lines[2:]:
        if re.match(r"^\d{1,2}\. [A-Z][^.]*$", line):
            heading = "## " + line   # a heading: where a chunk can start
            paragraphs += [current, heading] if current else [heading]
            current = ""
            continue
        current = (current + " " + line).strip()
        if line.endswith((".", "?", "!")):
            paragraphs.append(current)
            current = ""
    return title, updated, "\n".join(p for p in paragraphs + [current] if p), ""


def audience_of(path, text, said):
    """Who may see this document: what the page says, else the customer an order note names, else everyone."""
    if said:
        return said
    customer = re.search(r"\bfor ([A-Z][\w. ]*?):", text) if "orders" in path.parts else None
    if customer:
        return "customer:" + re.sub(r"[^a-z0-9]+", "-", customer.group(1).lower()).strip("-")   # "A. Patel" -> a-patel
    return "everyone"


def main():
    DOCS.mkdir(exist_ok=True)
    kept, counts = set(), {"new": 0, "changed": 0, "same": 0}
    for path in sorted(SOURCE.rglob("*")):
        if path.suffix == ".html":
            kind, (title, updated, text, said) = "web page", clean_web_page(path)
        elif path.suffix == ".pdf":
            cleaned = clean_pdf(path)
            if cleaned is None:
                print(f"not read: {path.relative_to(HERE)}: a PDF with no text in it (a scan?): nothing indexed")
                continue
            kind, (title, updated, text, said) = "PDF", cleaned
        elif path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
            print(f"not read: {path.relative_to(HERE)}: a picture: nothing indexed")
            continue
        else:
            continue
        source = path.relative_to(HERE)
        audience = audience_of(source, text, said)
        owner = "community" if "community" in source.parts else "shop"
        meta = f"title: {title}\nsource: {source}\ntype: {kind}\nupdated: {updated}\naudience: {audience}\nowner: {owner}\n---\n"
        doc = DOCS / (path.stem + ".md")
        before = doc.read_text(encoding="utf-8") if doc.exists() else None
        doc.write_text(meta + text + "\n", encoding="utf-8")
        kept.add(doc.name)
        status = "new" if before is None else "changed" if before != meta + text + "\n" else "same"
        counts[status] += 1
        print(f"{source} -> docs/{path.stem}.md ({len(text.split())} words, {status}" + (f", {audience}" if audience != "everyone" else "") + (f", owner: {owner})" if owner != "shop" else ")"))
    # Video 13: a document removed from source/ is removed from docs/ too, so the index drops it at the next update.
    removed = 0
    for doc in sorted(DOCS.glob("*.md")):
        if doc.name not in kept:
            doc.unlink()
            removed += 1
            print(f"docs/{doc.name} removed: its source is gone")
    print(f"{counts['new']} new · {counts['changed']} changed · {removed} removed · {counts['same']} same")


if __name__ == "__main__":
    main()
