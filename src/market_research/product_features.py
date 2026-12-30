"""Shared physical-product matrix labels, each tied to explicit source wording."""

import re

from .evidence import normalize

PATTERNS = {
    "heating": r"\b(?:heat(?:ing|ed)?|warm(?:ing)? compress|temperature (?:modes?|settings?|levels?)|warmth)\b",
    "air compression": r"\bair (?:compression|pressure|bags?)\b",
    "vibration": r"\bvibrat(?:ion|ions|ing|es?)\b",
    "massage roller": r"\b(?:(?:massag(?:ing|e)|eye|ergonomic) )+rollers?\b",
    "massage modes": r"\b(?:\d+|multiple|five) (?:smart )?(?:massage |relaxation )modes?\b",
    "automatic shut-off": r"\bauto(?:matic)?[ -](?:shut[ -]?off|power[ -]?off|switch[ -]?off)\b",
    "Bluetooth": r"\bbluetooth\b",
    "built-in audio": r"\bbuilt[ -]in (?:calming )?(?:music|speakers?)\b",
    "foldable design": r"\bfoldable\b",
    "rechargeable battery": r"\brechargeable\b",
    "battery capacity": r"\b\d+\s*mAh\b",
    "adjustable fit": r"\badjustable (?:fit|headband|strap)\b",
}
LABELS = {
    label: re.compile(pattern, re.IGNORECASE) for label, pattern in PATTERNS.items()
}
NEGATIVE = re.compile(
    r"\b(?:no|not|never|without|lacks?|doesn.t|don.t|can.t|cannot|unsupported|unavailable|sold separately|optional|coming soon)\b",
    re.IGNORECASE,
)


def labels(text):
    if (
        NEGATIVE.search(text)
        or "?" in text
        or re.search(
            r"\b(?:avoid|keep away|store safely|away from|do not|never|cannot|how to|what to check|vs|compared to)\b",
            text,
            re.IGNORECASE,
        )
    ):
        return ()
    return tuple(label for label, pattern in LABELS.items() if pattern.search(text))


def descriptions(main):
    """Read the whole page before budgeting excerpts. Prefer specifications."""
    for tag in main.select(
        'header, [class*="review" i], [id*="review" i], [class*="testimonial" i], '
        '[class*="recommend" i], [class*="related-products" i], .r-text, [role="navigation"]'
    ):
        tag.decompose()
    blocks = {}
    for tag in main.select(
        "h2,h3,h4,h5,h6,p,li,dt,tr,.spec-row,.item-title,[class$='-item-title'],[itemprop=description]"
    ):
        if tag.name == "li" and tag.find(["li", "p"]):
            continue
        if tag.name == "tr" and (
            not tag.find("td") or len(tag.find_all(["th", "td"])) != 2
        ):
            continue
        text = normalize(tag.get_text(" "))
        if tag.name == "dt" and (value := tag.find_next_sibling("dd")):
            text += " " + normalize(value.get_text(" "))
        if not text or text.startswith("Open media ") or len(text) > 1500:
            continue
        spec = tag.name in ("tr", "dt") or "spec-row" in tag.get("class", [])
        priority = 0 if spec else 1 if labels(text) else 2
        blocks.setdefault(text, priority)
    return " | ".join(sorted(blocks, key=blocks.get))[:6400]
