"""Video 20, to compare (not used by the app): search the pictures themselves with an image embedding (CLIP).

An image embedding puts a picture and a piece of text into the same space of vectors, so a question can be compared
with a picture directly, without reading it first. CLIP (clip-ViT-B-32, through sentence-transformers) was trained on
pictures and their captions: it knows what a picture is *of* ("a size chart", "a receipt"), not the numbers written in it.
It runs on your computer, in its own virtual environment (see README, "Image embeddings, to compare").

  python image_search.py "What UK size is an EU 42?"                 the pictures a guest may see, closest first
  python image_search.py "Which card is on my receipt?" --user a-patel

The pool is every picture in source/ (a scanned PDF is drawn as a picture first, with ocr.swift on a Mac), and who may
see each one is read from docs/ (ingest.py decided it: a receipt is its customer's only). Nothing here reads the text in
a picture: to answer from what CLIP found, the picture itself has to go to a model that can see (search20.py does that).
"""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).parent
MODEL = os.environ.get("IMAGE_EMBED_MODEL", "clip-ViT-B-32")
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".gif", ".webp")
_model = None


def model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL)
    return _model


def picture_file(path, out_dir):
    """A picture file as it is; a PDF's first page drawn as a PNG (macOS PDFKit, through ocr.swift)."""
    if path.suffix.lower() != ".pdf":
        return path
    out = pathlib.Path(out_dir) / (path.stem + ".page1.png")
    if not out.exists():
        subprocess.run(["swift", str(HERE / "ocr.swift"), str(path), "--render", str(out)], check=True, capture_output=True)
    return out


def audience(path):
    """Who may see a picture: the audience ingest.py gave its document in docs/ (nobody if it has none)."""
    doc = HERE / "docs" / (path.stem + ".md")
    if not doc.exists():
        return "nobody"
    meta = doc.read_text(encoding="utf-8").partition("\n---\n")[0]
    found = [line.split(": ", 1)[1] for line in meta.splitlines() if line.startswith("audience: ")]
    return found[0] if found else "nobody"


def pool(out_dir):
    """Every picture in source/, and scanned PDFs (a PDF whose docs/ file says type: picture)."""
    items = []
    for path in sorted((HERE / "source").rglob("*")):
        doc = HERE / "docs" / (path.stem + ".md")
        scanned = path.suffix == ".pdf" and doc.exists() and "\ntype: picture\n" in doc.read_text(encoding="utf-8")
        if path.suffix.lower() in IMAGE_TYPES or scanned:
            items.append(dict(source=str(path.relative_to(HERE)), file=str(picture_file(path, out_dir)), audience=audience(path)))
    return items


def embed_pictures(items):
    from PIL import Image
    return model().encode([Image.open(i["file"]).convert("RGB") for i in items], normalize_embeddings=True)


def embed_texts(texts):
    return model().encode(list(texts), normalize_embeddings=True)   # CLIP reads at most 77 tokens of each text


def search(question, items, vectors, user="guest"):
    """The pictures this user may see, closest to the question first: [(cosine similarity, item)]."""
    q = embed_texts([question])[0]
    allowed = ("everyone", f"customer:{user}")
    scored = [(float(v @ q), i) for i, v in zip(items, vectors) if i["audience"] in allowed]
    return sorted(scored, key=lambda s: -s[0])


if __name__ == "__main__":
    args = sys.argv[1:]
    user = args[args.index("--user") + 1] if "--user" in args else "guest"
    question = args[0]
    out = HERE / "rendered"; out.mkdir(exist_ok=True)   # a scanned PDF drawn as a picture
    items = pool(out)
    for score, item in search(question, items, embed_pictures(items), user):
        print(f"{score:.3f}  {item['source']}  ({item['audience']})")
