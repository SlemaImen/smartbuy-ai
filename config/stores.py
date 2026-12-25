"""Online shops recognized in a message, so that each can be searched on its own."""

import re

# Name shown and searched -> how people write it.
STORES = {
    "Amazon": r"amazon", "Fnac": r"fnac", "Darty": r"darty", "Boulanger": r"boulanger\.com|(?:chez|sur) boulanger",
    "MediaMarkt": r"media ?markt", "Coolblue": r"cool ?blue", "bol.com": r"bol\.com|(?:chez|sur|bij|bei) bol",
    "Vanden Borre": r"vanden ?borre", "Krëfel": r"kr[ëe]fel", "Cdiscount": r"cdiscount", "LDLC": r"ldlc",
    "Back Market": r"back ?market", "Rakuten": r"rakuten", "eBay": r"ebay", "Alternate": r"alternate\.(?:be|de|nl|fr)",
    "Saturn": r"(?:bei|chez|sur) saturn|saturn\.de", "Otto": r"(?:bei|chez|sur) otto|otto\.de",
}
_LINK = r"(?:(?:,|et|ou|and|or|und|oder)\s*)?(?:(?:chez|sur|from|at|on|bei|auf|von|من)\s+)?"
_NEGATION = r"(?:pas|sans|sauf|not|no|except|without|kein\w*|nicht|ohne|بدون)\s+(?:chez\s+|sur\s+|from\s+|on\s+|bei\s+|auf\s+|de\s+|d')?"


def find_stores(text: str) -> list[str]:
    """Shops the text asks for. A refused shop ("not on Amazon") is not one of them."""
    text = text.lower()
    return [
        name for name, pattern in STORES.items()
        if re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text)
        and not re.search(rf"(?<!\w){_NEGATION}(?:{pattern})(?!\w)", text)
    ]


def remove_stores(text: str) -> str:
    for pattern in STORES.values():
        text = re.sub(rf"(?<!\w)(?:{_NEGATION})?{_LINK}(?:{pattern})(?!\w)", " ", text, flags=re.I)
    return text


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("ë", "e").removesuffix(".com"))


def sold_by(seller: str | None, stores: list[str]) -> bool:
    """Whether the seller is one of the shops. "Amazon.fr - Seller" counts as Amazon."""
    known = _key(seller or "")
    return bool(known) and any(known.startswith(_key(s)) or (len(_key(s)) > 3 and _key(s) in known) for s in stores)
