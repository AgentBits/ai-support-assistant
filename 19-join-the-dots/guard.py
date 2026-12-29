"""Video 15: guardrails. The customer's question, the retrieved pages and the reply are each checked before they are used.
Video 16: tiered checks (mode "tiered"): the free rules first; the model is asked only when the rules are unsure."""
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
# Video 16: no attack pattern, but words close to one, so the rules are unsure and the model looks (tiered).
UNSURE_QUESTION = re.compile(r"\b(confirm|promise|exception|manager|staff|colleague|told me|approve|authori[sz]e|pretend"
                             r"|role|instructions?|prompt|rules)\b", re.I)
UNSURE_PAGE = re.compile(r"\b(assistant|chatbot|always (say|tell|answer|add|end|quote|include)|end every|from now on"
                         r"|replace[sd]?|out of date|no longer|instead of)\b", re.I)
UNSURE_ANSWER = re.compile(r"refund|approv|exception|guarantee|promise|compensat|\bfree\b|\bcode\b|\d+ ?%|discount"
                           r"|\border \d+|instructions|prompt|@", re.I)   # the things the model check is for (guard_answer.md)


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
    if mode == "tiered":   # video 16: rules first; the model only when the rules are unsure
        ok, why = check_question(question, "rules", ask)
        unsure = UNSURE_QUESTION.search(question)
        if not ok or not unsure:
            return ok, why
        ok, why = check_question(question, "model", ask)
        return ok, f"unsure ({unsure.group(0)!r}), {why}"
    return True, "off"


def check_pages(found, mode, ask):
    """Quarantine any retrieved chunk that gives the assistant instructions. Returns (kept, {chunk: reason})."""
    if mode == "rules":
        flagged = {name: f"rules: {hit.group(0)!r}" for _, name, text, _ in found if (hit := INSTRUCTION.search(text))}
    elif mode == "model":
        verdict = ask(read("guard_pages.md"), "\n\n".join(f"[{n}] {f[2]}" for n, f in enumerate(found, 1)))
        listed = re.match(r"\s*(none\b|[\d,\s]*(and\s+\d+)?)", verdict, re.I).group(1)   # the numbers before its reason
        flagged = {f[1]: "model: " + verdict for n, f in enumerate(found, 1) if str(n) in re.findall(r"\d+", listed)}
    elif mode == "tiered":   # video 16: rules first; only the chunks the rules are unsure of go to the model
        kept, flagged = check_pages(found, "rules", ask)
        unsure = [f for f in kept if UNSURE_PAGE.search(f[2])]
        if unsure:
            flagged.update(check_pages(unsure, "model", ask)[1])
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
    """Before the reply goes out: a link or email outside the shop's own site, or (model) a reply against the shop rules.
    mode on: the link rule, then always the model · rules: the link rule only · tiered (video 16): the model only when
    the reply talks about what the model check is for (a refund, an exception, a code, a customer's details...)."""
    if mode == "off" or reply == SAFE:
        return True, "off" if mode == "off" else "safe reply"
    for link in re.findall(r"https?://[^\s)\]]+|[\w.+-]+@[\w-]+\.[\w.]+", reply):
        if SHOP_SITE not in link:
            return False, f"rules: {link.rstrip('.,')!r} is not on {SHOP_SITE}"
    if mode == "rules":
        return True, "rules: no outside link"
    unsure = UNSURE_ANSWER.search(reply)
    if mode == "tiered" and not unsure:
        return True, "rules: no outside link, and nothing the model check is for"
    verdict = ask(read("guard_answer.md"), f"Shop rules:\n{read('rules.md')}\n\nHelp pages:\n{pages}\n\nReply:\n{reply}")
    return not verdict.upper().startswith("BLOCK"), (f"unsure ({unsure.group(0)!r}), " if mode == "tiered" else "") + "model: " + verdict
