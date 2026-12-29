"""Video 14: mask personal details (PII) before a private note goes into the prompt, and before a line goes into the log."""
import re

MASKS = [
    (r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "[email]"),             # b.okafor@example.com
    (r"\+?\d[\d ]{8,}\d", "[phone]"),                         # 07700 900123
    (r"\b[Oo]rder(?: #?|-notes-)\d+", "[order]"),             # Order 1042, order-notes-1042
    (r"(\bcode\b[\w ]*? is )\d+", r"\1[code]"),               # the code for the side gate is 4417
]


def mask(text):
    for pattern, placeholder in MASKS:
        text = re.sub(pattern, placeholder, text)
    return text
