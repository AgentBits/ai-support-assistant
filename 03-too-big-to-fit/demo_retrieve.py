"""Watch retrieve() work: the question's words, the little words left out, and every page's count. Python only.

It uses app.py's own words() and retrieve(), so what it prints is exactly what the app does.
Run it with:  python3 demo_retrieve.py "How long does delivery take?"
              python3 demo_retrieve.py                       (the video's eight test questions)
              python3 demo_retrieve.py --help-dir web/help   (another copy of the help centre)
              add  --out out.json  to save the numbers
"""
import json
import pathlib
import re
import sys

import app

QUESTIONS = ["How long does delivery take?", "Do you sell gift cards?",
             "Hi, I bought shoes from you. How long do I have to return them?", "Can I return shoes I wore once?",
             "Can I get a refund?", "Can I send them back?", "Where is my parcel?",
             "Which payment methods do you take?"]


def explain(question):
    all_words = re.findall(r"[a-z0-9]+", question.lower())
    asked = app.words(question)
    pages = [{"page": name, "matched": sorted(asked & app.words(text)), "count": len(asked & app.words(text))}
             for name, text in app.PAGES]
    kept = [name for name, _ in app.retrieve(question)]
    # Pages with the same count stay in file order (Python's sort is stable), so a tie goes to the earlier file.
    return {"question": question, "words": all_words, "left_out": [w for w in all_words if w in app.COMMON],
            "kept_words": sorted(asked), "pages": pages, "retrieved": kept}


if __name__ == "__main__":
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        out = args.pop(args.index("--out") + 1)
        args.remove("--out")
    if "--help-dir" in args:
        folder = pathlib.Path(args.pop(args.index("--help-dir") + 1))
        args.remove("--help-dir")
        app.PAGES[:] = [(p.name, p.read_text(encoding="utf-8").strip()) for p in sorted(folder.glob("*.md"))]
    results = [explain(q) for q in (args or QUESTIONS)]
    for r in results:
        print(f"\n{r['question']}\n  words: {' '.join(r['words'])}\n  left out: {' '.join(r['left_out'])}"
              f"\n  kept: {' '.join(r['kept_words'])}")
        ranked = sorted(r["pages"], key=lambda p: -p["count"])   # ties keep file order, as in retrieve()
        for p in ranked:
            if p["count"]:
                print(f"  {p['count']}  {p['page']:<40} {' '.join(p['matched'])}")
        zeros = sum(1 for p in ranked if not p["count"])
        if zeros:
            print(f"  0  ({zeros} pages contain none of the words)")
        print("  retrieved:", ", ".join(r["retrieved"]) or "nothing")
    if out:
        json.dump(results, open(out, "w"), indent=1)
