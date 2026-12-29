"""How big is our help centre to the model? Counts the tokens of each part of the prompt. Python only, no packages.

The model's server counts them for us: every reply says how many tokens it read (prompt_tokens).
An empty prompt still costs a few tokens (the chat template), so we measure that once and take it off each part.
Run it with:  python3 demo_tokens.py            (uses the same LLM_* settings as app.py)
              python3 demo_tokens.py out.json   (also saves the numbers)
"""
import json
import sys
import urllib.request

import app


def prompt_tokens(system, user=""):
    body = {"model": app.LLM_MODEL, "max_tokens": 1, "temperature": 0, "seed": 2,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    headers = {"Content-Type": "application/json"}
    if app.LLM_API_KEY:
        headers["Authorization"] = "Bearer " + app.LLM_API_KEY
    request = urllib.request.Request(app.LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=300) as reply:
        return json.load(reply)["usage"]["prompt_tokens"]


if __name__ == "__main__":
    question = "How long does delivery take?"
    empty = prompt_tokens("")
    part = lambda text: prompt_tokens(text) - empty
    parts = {"instructions.md": part(app.read("instructions.md")), "rules.md": part(app.read("rules.md")),
             "examples.md": part(app.read("examples.md"))}
    pages = {name: part(text) for name, text in app.PAGES}
    asked = prompt_tokens("", question) - empty
    # Every page in the prompt, built the way the video's "all pages" test built it.
    everything = (app.read("instructions.md") + "\n\nShop rules:\n" + app.read("rules.md") + "\n\nHelp pages:\n"
                  + "\n\n".join(text for _, text in app.PAGES) + "\n\n" + app.read("examples.md") + "\n")
    whole = prompt_tokens(everything, question)
    retrieved = prompt_tokens(app.prompt_for(question), question)
    added = empty + sum(parts.values()) + sum(pages.values()) + asked
    out = {"model": app.LLM_MODEL, "empty_prompt": empty, "parts": parts, "pages": pages, "question": asked,
           "pages_total": sum(pages.values()), "sum_of_parts": added, "all_pages_prompt": whole,
           "joins": whole - added, "retrieved_prompt": retrieved,
           "average_page": round(sum(pages.values()) / len(pages), 1)}
    for name, n in pages.items():
        print(f"{n:5}  {name}")
    print(f"\nall 30 pages: {out['pages_total']} tokens, about {out['average_page']} a page")
    print(f"instructions {parts['instructions.md']}, rules {parts['rules.md']}, examples {parts['examples.md']}, "
          f"question {asked}, empty prompt {empty}")
    print(f"added up: {added} · the whole prompt in one go: {whole} (the {whole - added} extra are the joins: "
          f"headings and line breaks between parts)")
    print(f"only the 2 retrieved pages: {retrieved} tokens")
    if len(sys.argv) > 1:
        json.dump(out, open(sys.argv[1], "w"), indent=1)
