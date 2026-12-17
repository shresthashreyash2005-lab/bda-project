"""Shared helpers: sentence splitting, entity protection, glossary."""
import json, re
from config import DATA

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
PATTERN = re.compile(
    rf"(?:₹|Rs\.?|INR)\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:lakh|crore))?"   # money
    rf"|\b\d{{1,2}}\s(?:{MONTHS})\s\d{{4}}\b"                          # dates
    rf"|\b\d+(?:\.\d+)?\s?%"                                           # percentages
    rf"|\b\d[\d,]*(?:\.\d+)?\b"                                        # other numbers
)
SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\u0900-\u097F])")

with open(DATA / "glossary.json", encoding="utf-8") as f:
    GLOSSARY = json.load(f)

def split_sentences(text):
    return [s.strip() for s in SPLIT.split(str(text).strip()) if s.strip()]

def protect(text, lang):
    """Replace numbers/dates/amounts/scheme names with tokens so the MT model can't corrupt them."""
    mapping = {}
    def put(value):
        tok = f"XQ{len(mapping)}QX"
        mapping[tok] = value
        return tok
    for name, tr in sorted(GLOSSARY["schemes"].items(), key=lambda x: -len(x[0])):
        text = re.sub(re.escape(name), lambda m: put(tr[lang]), text, flags=re.I)
    text = PATTERN.sub(lambda m: put(m.group(0)), text)
    return text, mapping

def restore(text, mapping):
    ok = 0
    for tok, val in mapping.items():
        if tok in text:
            ok += 1
            text = text.replace(tok, val)
    return text, (ok / len(mapping) if mapping else 1.0)
