"""Watch ingest.py's parser read one web page: every tag it opens, and whether its text is kept or left out.

It runs the real PageText parser from ingest.py and prints the page's tags as a tree, with each piece of text
marked KEPT or left out (and why). The result is exactly what ingest.py writes for that page.
Run it with:  python3 demo_parse.py                                   (the order-changes page)
              python3 demo_parse.py source/site/international-delivery.html
              add an output file name to save the steps as JSON
"""
import json
import pathlib
import sys

import ingest


class Traced(ingest.PageText):
    """The same parser, writing down each step."""

    def __init__(self):
        super().__init__()
        self.depth, self.steps, self.left_out_tags = 0, [], []

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class")
        before = len(self.skipping)
        super().handle_starttag(tag, attrs)
        if len(self.skipping) > before:
            self.left_out_tags.append(f"<{tag}{' class=' + cls if cls else ''}>")
        if tag not in ("meta", "link", "br"):
            self.steps.append({"kind": "tag", "tag": tag, "class": cls, "depth": self.depth,
                               "left_out": bool(self.skipping), "in_article": self.in_article})
            self.depth += 1

    def handle_endtag(self, tag):
        before = len(self.skipping)
        super().handle_endtag(tag)
        if len(self.skipping) < before:
            self.left_out_tags.pop()
        if tag not in ("meta", "link", "br"):
            self.depth -= 1

    def handle_data(self, data):
        before = len(self.lines), self.title
        super().handle_data(data)
        if not data.strip():
            return
        kept = len(self.lines) != before[0] or self.title != before[1] or self.cell is not None
        why = ("kept" if kept else "outside the article" if not self.in_article else
               f"inside a left-out {self.left_out_tags[-1]}" if self.skipping else "left out")
        self.steps.append({"kind": "text", "text": " ".join(data.split()), "depth": self.depth, "fate": why})


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.endswith(".json")]
    path = pathlib.Path(args[0]).resolve() if args else ingest.SOURCE / "site/changing-or-cancelling-an-order.html"
    page = Traced()
    page.feed(path.read_text(encoding="utf-8"))
    title, updated, text = ingest.clean_web_page(path)
    same = (page.title, page.updated, "\n".join(page.lines)) == (title, updated, text)
    for s in page.steps:
        pad = "  " * s["depth"]
        if s["kind"] == "tag":
            print(f"{pad}<{s['tag']}{' class=' + s['class'] if s['class'] else ''}>{'   (left out)' if s['left_out'] else ''}")
        else:
            print(f"{pad}{'KEPT ' if s['fate'] == 'kept' else '  -  '}{s['text'][:70]}{'' if s['fate'] == 'kept' else '   (' + s['fate'] + ')'}")
    print("\nsame as ingest.py:", same)
    out = [a for a in sys.argv[1:] if a.endswith(".json")]
    if out:
        json.dump({"page": str(path.relative_to(ingest.HERE)), "steps": page.steps, "title": page.title,
                   "updated": page.updated, "text": page.lines, "same_as_ingest": same}, open(out[0], "w"), indent=1)
