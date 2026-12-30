"""Understand follow-up messages with keywords: "cheaper", "more RAM", "rather Lenovo"."""

import re
from typing import Any

from qavyn.application.services.request_analyzer import RequestAnalyzer, parse_amount
from qavyn.config.brands import find_brands
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

CHEAPER = re.compile(r"moins cher|cheaper|günstiger|billiger|أرخص")
COMPARE = re.compile(r"compar|vergleich|قارن")
DETAILS = re.compile(r"détail|detail|avis|review|bewertung|تفاصيل|تقييم")
TRUST = re.compile(
    r"fiable|fiabilité|confiance|garantie|retours?\b|vendeur|trust|reliab|warranty|returns?\b|seller|"
    r"seriös|vertrau|rückgabe|händler|موثوق|ضمان|إرجاع|البائع"
)
PRICES = re.compile(
    r"(?:évolution|historique) (?:du|des) prix|bon moment|attendre|price (?:history|trend)|good time|wait\b|"
    r"preis(?:verlauf|entwicklung)|abwarten|تاريخ السعر|تطور السعر"
)
# Needs a rank right after the verb: "buy the 2", not "I want to buy 2 phones".
BUY = re.compile(
    r"(?:ach[eè]te[rz]?|commande[rz]?|ajoute[rz]?|mets|buy|order|add|kaufen?|bestellen?|اشتر\w*|أضف|اطلب)\s+"
    r"(?:(?:le|la|the|das|den|die|nummer|number|numéro|produit|product|produkt|المنتج|رقم)\s+|n°\s*|#)+\d"
)
ORDERS = re.compile(
    r"\b(?:mes|ma|my|meine) (?:dernières? |last |latest |letzten? )?(?:commandes?|orders?|bestellung(?:en)?)\b|طلباتي|طلبي"
)
FAVORITE = re.compile(r"favori|\bgarde|\bsave\b|\bkeep\b|speicher|\bmerk|احفظ|المفضلة")
THANKS = re.compile(r"merci|thank|danke|شكرا|parfait|super|great")
SMALL_TALK = re.compile(
    r"\W*(?:merci(?: beaucoup)?|bonjour|salut|ok(?:ay)?|parfait|super|thanks?(?: you)?|hello|hi|great|"
    r"danke(?: schön)?|hallo|شكرا|شكراً|مرحبا|مرحباً)\W*"
)
_POLITE = r"(?:[\s,]+(?:merci|s'il vous plaît|stp|please|thanks|bitte|danke|شكرا))?"
YES = re.compile(
    rf"\W*(?:oui|ok(?:ay)?|d'accord|vas[- ]y|allez[- ]y|yes|sure|go(?: ahead)?|ja|gerne|einverstanden|نعم|موافق){_POLITE}\W*"
)
NO = re.compile(rf"\W*(?:non|no|nope|nein|lieber nicht|laisse(?:z)?|لا){_POLITE}\W*")
RETRY = re.compile(r"\W*(?:réessa\w+|reprend\w*|retry|try again|resume|erneut(?: versuchen)?|nochmal|أعد المحاولة)\W*")
_RANK = re.compile(r"(?<![\w.,])#?(\d{1,2})(?![\w.,]*\d)(?!\s*(?:go|gb|to|tb|€|eur))")


def find_ranks(text: str) -> list[int]:
    return [int(n) for n in _RANK.findall(text.lower())]


def refine(
    current: CustomerRequest, limits: dict[str, Any], priority: str | None = None
) -> CustomerRequest:
    priorities = [priority] if priority and priority not in current.priorities else []
    return current.model_copy(update={
        "hard_constraints": current.hard_constraints.model_copy(update=limits),
        "priorities": [*current.priorities, *priorities],
    })


def next_request(
    text: str, current: CustomerRequest | None, products: list[dict[str, Any]], answering: bool
) -> CustomerRequest:
    """Combine a message with the current request. `answering`: the message answers our question."""
    parsed = RequestAnalyzer().analyze_offline(text)
    if current is None:
        return parsed

    lowered = text.lower()
    limits = current.hard_constraints
    changes: dict[str, Any] = {}

    if answering and parsed.category == "other":
        number = re.search(r"\d[\d\s.,]*", text)
        if number:
            changes["max_budget"] = parse_amount(number.group().strip(" .,"))
        return refine(current, changes)

    if CHEAPER.search(lowered):
        if parsed.hard_constraints.max_budget:
            changes["max_budget"] = parsed.hard_constraints.max_budget
        elif products:
            cheapest = min(p["total_price"] for p in products)
            changes["max_budget"] = max(cheapest, round(products[0]["total_price"] * 0.9, 2))
        elif limits.max_budget:
            changes["max_budget"] = round(limits.max_budget * 0.9, 2)
        return refine(current, changes, priority="price")
    if re.search(r"plus de ram|more ram|mehr ram|رام أكثر|ذاكرة أكبر", lowered):
        changes["min_ram_gb"] = parsed.hard_constraints.min_ram_gb or (limits.min_ram_gb or 8) * 2
        return refine(current, changes)
    if re.search(r"mieux not|better review|better rated|besser bewertet|تقييم أفضل", lowered):
        return refine(current, changes, priority="reviews")

    # A message naming a product starts a new search; one with only criteria refines the current one.
    if parsed.category != "other":
        return parsed
    changes = parsed.hard_constraints.model_dump(exclude_none=True)
    brands = find_brands(text)
    if not changes and not brands and not parsed.stores:
        return parsed
    refined = refine(current, changes)
    if parsed.stores:
        refined.stores = parsed.stores
    if parsed.brands:
        old = {b.lower() for b in current.brands}
        words = [w for w in (current.search_terms or current.raw_query).split() if w.lower() not in old]
        refined.brands = parsed.brands
        refined.search_terms = " ".join([*words, *parsed.brands])
    refined.excluded_brands = list(dict.fromkeys([*current.excluded_brands, *parsed.excluded_brands]))
    return refined
