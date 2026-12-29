"""Watch ingest.py clean the PDF: which lines are headers, footers or page numbers, and how broken lines are joined.

It follows the same steps as clean_pdf() in ingest.py, prints what happens to every line, and checks that the
result is exactly what ingest.py writes. Needs pypdf (see README, "Install").
Run it with:  python3 demo_pdf.py            (prints the steps)
              python3 demo_pdf.py out.json   (also saves them)
"""
import json
import re
import sys
from collections import Counter

from pypdf import PdfReader

import ingest

PDF = ingest.SOURCE / "pdf/terms-of-sale.pdf"

if __name__ == "__main__":
    pages = [page.extract_text().split("\n") for page in PdfReader(PDF).pages]
    counts = Counter(line for page in pages for line in set(page))
    on_every_page = {line for line, n in counts.items() if n == len(pages)}
    trace = []   # every line: page, text, what happens to it
    for p, page in enumerate(pages, 1):
        for line in page:
            why = ("on every page" if line in on_every_page else
                   "page number" if re.match(r"^Page \d+ of \d+", line) else "empty" if not line.strip() else "kept")
            trace.append({"page": p, "line": line, "fate": why})
    kept = [t["line"].strip() for t in trace if t["fate"] == "kept"]
    paragraphs, current, parts, joins = [], "", [], []
    for line in kept[2:]:   # lines 0 and 1 are the title and the version date
        if re.match(r"^\d{1,2}\. [A-Z][^.]*$", line):
            if current:
                paragraphs.append(current)
                joins.append(parts)
            paragraphs.append(line)
            joins.append([line])
            current, parts = "", []
            continue
        current, parts = (current + " " + line).strip(), parts + [line]
        if line.endswith((".", "?", "!")):
            paragraphs.append(current)
            joins.append(parts)
            current, parts = "", []
    if current:
        paragraphs.append(current)
        joins.append(parts)
    title, updated, text = ingest.clean_pdf(PDF)
    same = "\n".join(paragraphs) == text
    out = {"pages": len(pages), "on_every_page": sorted(on_every_page), "trace": trace,
           "paragraphs": [{"text": t, "from_lines": j} for t, j in zip(paragraphs, joins)],
           "title": title, "updated": updated, "same_as_ingest": same}
    for t in trace:
        if t["fate"] != "kept":
            print(f"page {t['page']}: removed ({t['fate']}): {t['line']}")
    longest = max(out["paragraphs"], key=lambda p: len(p["from_lines"]))
    print(f"\n{sum(t['fate'] == 'kept' for t in trace)} lines kept, joined into {len(paragraphs)} paragraphs and headings.")
    print(f"The most lines joined into one paragraph: {len(longest['from_lines'])}:")
    for line in longest["from_lines"]:
        print("   ", line)
    print("same as ingest.py:", same)
    if len(sys.argv) > 1:
        json.dump(out, open(sys.argv[1], "w"), indent=1)
