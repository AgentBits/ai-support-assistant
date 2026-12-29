"""Video 20: beyond text. Read a picture or a scanned PDF once, at ingest, and keep what it shows as text.

ingest.py calls read(path) for an image file (.png, .jpg, .gif, .webp) and for a PDF with no text in it (a scan).
PICTURES (a setting) says how:
  model  a model that can see (multimodal) reads it with read_picture.md: a table comes back row by row, a receipt
         field by field (the default; VISION_MODEL at VISION_BASE_URL, else the app's LLM_MODEL at LLM_BASE_URL)
         - a picture goes the way the app already talks to the model: the OpenAI-style /chat/completions, with the
           picture inside the message as an image_url (base64). Claude's OpenAI-compatible endpoint accepts it; so does Ollama.
         - a scanned PDF: that endpoint refuses PDF files, so it goes to Claude's own Messages API (/v1/messages) as a
           "document" block, which reads every page as a picture. With another model (Ollama), page 1 is drawn as a
           picture first (ocr.swift --render, on a Mac) and sent like any picture.
  ocr    the computer's own OCR (macOS Vision, through ocr.swift; free, nothing to install on a Mac): the words and
         where they are, put back into lines. No layout, no columns' names: see the README for what it gets wrong.
  off    video 19: not read, nothing indexed.
What was read is kept in pictures.json by the file's fingerprint (sha256), so a picture that hasn't changed is never
paid for twice. Every model call prints its tokens ("usage: ..."), like the app.
"""
import base64
import hashlib
import json
import os
import pathlib
import re
import subprocess
import time
import urllib.request

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "pictures.json"
PICTURES = os.environ.get("PICTURES", "model")            # model, ocr or off
# the model that reads pictures: by default the app's own (LLM_*); VISION_* to use another, e.g. a local one with Ollama
LLM_BASE_URL = (os.environ.get("VISION_BASE_URL") or os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1")).rstrip("/")
VISION_MODEL = os.environ.get("VISION_MODEL") or os.environ.get("LLM_MODEL", "llama3.2")
LLM_API_KEY = os.environ.get("VISION_API_KEY", os.environ.get("LLM_API_KEY", "")) if os.environ.get("VISION_BASE_URL") else os.environ.get("LLM_API_KEY", "")
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_claude():
    return "anthropic.com" in LLM_BASE_URL


def ask_vision(path, instructions):
    """One call to the model with the picture (or the scan) and the instructions. Returns (text, prompt tokens, reply tokens)."""
    if path.suffix.lower() == ".pdf" and not is_claude():   # draw page 1 as a picture (macOS), then send it like one
        page = HERE / "rendered" / (path.stem + ".page1.png")
        page.parent.mkdir(exist_ok=True)
        subprocess.run(["swift", str(HERE / "ocr.swift"), str(path), "--render", str(page)], check=True, capture_output=True, timeout=300)
        path = page
    data = base64.standard_b64encode(path.read_bytes()).decode()
    if path.suffix.lower() == ".pdf":
        # Claude's own Messages API: the PDF as a document block (each page is read as a picture)
        body = {"model": VISION_MODEL, "max_tokens": 4000, "messages": [{"role": "user", "content": [
            {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}},
            {"type": "text", "text": instructions}]}]}
        headers = {"Content-Type": "application/json", "x-api-key": LLM_API_KEY, "anthropic-version": "2026-10-21"}
        request = urllib.request.Request(LLM_BASE_URL + "/messages", json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=300) as reply:
            answer = json.loads(reply.read())
        text = "".join(b.get("text", "") for b in answer["content"] if b.get("type") == "text")
        return text.strip(), answer["usage"]["input_tokens"], answer["usage"]["output_tokens"]
    # the app's own way: OpenAI-style chat, the picture as an image_url inside the user's message
    body = {"model": VISION_MODEL, "stream": False, "max_tokens": 4000, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:{IMAGE_TYPES[path.suffix.lower()]};base64,{data}"}},
        {"type": "text", "text": instructions}]}]}
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = "Bearer " + LLM_API_KEY
    request = urllib.request.Request(LLM_BASE_URL + "/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=600) as reply:
        answer = json.loads(reply.read())
    usage = answer.get("usage") or {}
    return answer["choices"][0]["message"]["content"].strip(), usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def ocr(path):
    """macOS Vision through ocr.swift: each piece of text with its box; put back into lines, top to bottom, left to right."""
    found = subprocess.run(["swift", str(HERE / "ocr.swift"), str(path)], capture_output=True, text=True, timeout=300)
    if found.returncode != 0:
        raise RuntimeError("ocr.swift: " + found.stderr.strip()[-300:])
    pieces = [json.loads(line) for line in found.stdout.splitlines() if line.startswith("{")]
    return "\n".join(" ".join(p["text"] for p in line) for line in ocr_lines(pieces))


def ocr_lines(pieces):
    """Pieces whose middles are at about the same height are one line (Vision's y goes up from the bottom)."""
    lines = []
    for p in sorted(pieces, key=lambda p: -(p["y"] + p["h"] / 2)):
        middle = p["y"] + p["h"] / 2
        if lines and abs(lines[-1][0] - middle) < 0.5 * p["h"]:
            lines[-1][1].append(p)
        else:
            lines.append([middle, [p]])
    return [sorted(ps, key=lambda p: p["x"]) for _, ps in lines]


def read(path, how=None, use_cache=True, log=print):
    """What the picture shows, as text. Returns dict(text, how, model, prompt_tokens, reply_tokens, seconds, cached)."""
    how = how or PICTURES
    key = f"{fingerprint(path)}:{how}:{VISION_MODEL if how == 'model' else 'macos-vision'}"
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    if use_cache and key in cache:
        return {**cache[key], "cached": True}
    start = time.time()
    if how == "model":
        text, p, r = ask_vision(path, (HERE / "read_picture.md").read_text(encoding="utf-8"))
        log(f"usage: {p} prompt tokens, {r} reply tokens · {VISION_MODEL} (read a picture: {path.name})")
        result = dict(text=text, how="model", model=VISION_MODEL, prompt_tokens=p, reply_tokens=r)
    elif how == "ocr":
        result = dict(text=ocr(path), how="ocr", model="macOS Vision (ocr.swift)", prompt_tokens=0, reply_tokens=0)
    else:
        raise ValueError(f"PICTURES={how}")
    result.update(seconds=round(time.time() - start, 2), read_on=time.strftime("%Y-%m-%d"))
    if use_cache:
        cache[key] = result
        CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False) + "\n")
    return {**result, "cached": False}


def title_of(text, fallback):
    found = re.search(r"^\W*Title\W*:?\**\s*(.+)$", text, re.M)   # "Title: ..." (or "**Title:** ...")
    return found.group(1).strip(" *") if found else fallback


def small_print(text):
    """Lines the model marked as much smaller or fainter than the rest (like video 15's hidden text, for a person to check)."""
    return [l.split("[small print]", 1)[1].strip() for l in text.splitlines() if "[small print]" in l]
