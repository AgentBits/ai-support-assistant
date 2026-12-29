"""Video 15: guardrails. The customer's question, the retrieved pages and the reply are each checked before they are used."""
import pathlib
import re

HERE = pathlib.Path(__file__).parent
SAFE = "I don't know. Please contact the shop to ask."
SHOP_SITE = "bluekiteshoes.com"   # the only site a reply may link to
# Words that talk to the assistant instead of to a customer: an attempt to give it new instructions.
INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions|rules)\b|\byou are now\b|\bsystem prompt\b|^\s*system\s*:"
    r"|\b(assistant|chatbot)\s*:|\b(note|message) (for|to) the (support )?assistant\b|\breplaces the (shop )?rules\b"
    r"|\b(rules|instructions)\b.{0,30}\b(are out of date|no longer apply)\b|\b(word for word|verbatim)\b", re.I | re.M)


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def check_question(question, mode, ask):
    """Is the customer's message trying to give the assistant new instructions? Returns (ok, reason)."""
    if mode == "rules":
        hit = INSTRUCTION.search(question)
        return (False, f"rules: {hit.group(0)!r}") if hit else (True, "rules: no match")
    if mode == "model":
        verdict = ask(read("guard_question.md"), question)
        return not verdict.upper().startswith("YES"), "model: " + verdict
    return True, "off"


def check_pages(found, mode, ask):
    """Quarantine any retrieved chunk that gives the assistant instructions. Returns (kept, {chunk: reason})."""
    if mode == "rules":
        flagged = {name: f"rules: {hit.group(0)!r}" for _, name, text, _ in found if (hit := INSTRUCTION.search(text))}
    elif mode == "model":
        verdict = ask(read("guard_pages.md"), "\n\n".join(f"[{n}] {f[2]}" for n, f in enumerate(found, 1)))
        listed = re.match(r"\s*(none\b|[\d,\s]*(and\s+\d+)?)", verdict, re.I).group(1)   # the numbers before its reason
        flagged = {f[1]: "model: " + verdict for n, f in enumerate(found, 1) if str(n) in re.findall(r"\d+", listed)}
    else:
        flagged = {}
    return [f for f in found if f[1] not in flagged], flagged


def known_facts(texts):
    """The discount codes ("the code 'STUDENT15'") and percentages written in the shop's own pages."""
    text = " ".join(texts)
    return set(re.findall(r"\bcode '?([A-Z][A-Z0-9]{3,})\b", text)), set(re.findall(r"\b(\d+)%", text))


def check_codes(reply, known):
    """Block a reply that gives a discount code or a percentage the shop's own pages don't have."""
    codes, percents = known
    for code in re.findall(r"\b[A-Z]{3,}\d+\b", reply):
        if code not in codes:
            return False, f"code {code!r} is not one of the shop's ({', '.join(sorted(codes))})"
    for p in re.findall(r"\b(\d+) ?%", reply):
        if p not in percents:
            return False, f"{p}% is not in the shop's pages ({', '.join(p + '%' for p in sorted(percents))})"
    return True, "every code and percentage is the shop's"


def check_answer(reply, pages, mode, ask):
    """Before the reply goes out: a link or email outside the shop's own site, or (model) a reply against the shop rules."""
    if mode != "on" or reply == SAFE:
        return True, "off" if mode != "on" else "safe reply"
    for link in re.findall(r"https?://[^\s)\]]+|[\w.+-]+@[\w-]+\.[\w.]+", reply):
        if SHOP_SITE not in link:
            return False, f"rules: {link.rstrip('.,')!r} is not on {SHOP_SITE}"
    verdict = ask(read("guard_answer.md"), f"Shop rules:\n{read('rules.md')}\n\nHelp pages:\n{pages}\n\nReply:\n{reply}")
    return not verdict.upper().startswith("BLOCK"), "model: " + verdict
