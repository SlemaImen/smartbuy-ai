"""Step 1 — Extract structured criteria from a natural-language query.

Uses Claude when credentials are configured; falls back to keyword/regex
extraction (French, English, German, Arabic) otherwise.
"""

import logging
import re
from typing import Literal

from pydantic import BaseModel

from config.brands import find_brands
from models.customer_request import CustomerRequest, HardConstraints, Priority
from tools.llm_client import parse_structured

logger = logging.getLogger(__name__)

REQUEST_ANALYSIS_PROMPT = """\
Extract purchase criteria from a shopping request. Use null (or an empty list) for \
anything the user did not state; do not guess.

- search_terms: 2 to 8 words for a Google Shopping search (product, brand, model, key \
specs), in the language of the delivery country. Leave out budget, delivery and filler.
- category: short English noun such as laptop, smartphone, headphones, tv.
- max_budget: in EUR. Storage and RAM in GB (1 TB = 1024).
- priorities: only criteria the user stressed (cheap = price, gaming = performance, \
long battery life = battery)."""

_CURRENCY = r"(?:€|euros?\b|eur\b|e\b|يورو)"
_AMOUNT = r"(?<!\w)(\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+(?:[.,]\d{1,2})?)"
_BUDGET_WORDS = (
    r"(?:budget|max(?:imum|imal)?\b|moins de|jusqu.?[àa]|under|below|less than|up to|"
    r"unter|bis(?: zu)?\b|höchstens|weniger als|ميزانية|أقصى|أقل من)"
)
_UNIT = r"(go|gb|to|tb|جيجا|تيرا)"

_CATEGORIES = {
    "headphones": r"casques?|écouteurs|headphones?|headset|earbuds|kopfhörer|airpods|سماعات|سماعة",
    "laptop": r"ordinateurs? portables?|pc portables?|laptops?|notebooks?|macbook|حاسوب|لابتوب",
    "smartphone": r"smartphones?|téléphones?|telephones?|phones?|handys?|iphone|هاتف|جوال",
    "tablet": r"tablettes?|tablets?|ipad|لوحي",
    "tv": r"télés?|téléviseurs?|tvs?|televisions?|fernseher|تلفاز|تلفزيون",
    "monitor": r"écrans?|moniteurs?|monitors?|bildschirm|شاشة",
    "smartwatch": r"montres?|smartwatch|watch|smartuhr|ساعة",
    "camera": r"appareils? photo|cameras?|kamera|كاميرا",
    "console": r"consoles?|playstation|xbox|switch|spielkonsole",
    "printer": r"imprimantes?|printers?|drucker|طابعة",
}
_CONDITIONS = {
    "refurbished": r"reconditionnée?s?|refurbished|renewed|generalüberholt|مجدد",
    "used": r"d'occasion|occasion|used|second[- ]hand|gebraucht|مستعمل",
    "new": r"neufs?|neuves?|new|neue?[rsn]?|جديد",
}
_COUNTRIES = {
    "BE": r"belgique|belgium|belgien|بلجيكا",
    "FR": r"france|frankreich|فرنسا",
    "NL": r"pays-bas|netherlands|niederlande|هولندا",
    "DE": r"allemagne|germany|deutschland|ألمانيا",
}
_PRIORITIES = {
    "price": r"pas cher|bon marché|cheap|affordable|günstig\w*|billig\w*|رخيص",
    "battery": r"batterie|autonomie|battery|akku\w*|بطارية",
    "performance": r"gaming|gamer|puissante?|powerful|performance|leistung\w*|للألعاب",
    "warranty": r"garantie|warranty|ضمان",
    "reviews": r"mieux notée?s?|bien notée?s?|best rated|well reviewed|gut bewertet",
}
_USE_CASES = {
    "programming": r"programmer|programmation|programming|coder|coding|programmieren|للبرمجة",
    "gaming": r"gaming|gamer|jeux|spiele|للألعاب",
    "office": r"bureautique|bureau|office|büro",
    "photo": r"photos?|foto",
    "video": r"vid[ée]os?",
    "study": r"études?|étudiante?|student|studium",
}
_FILLER = (
    r"je|cherche|recherche|voudrais|veux|un|une|des|du|de|le|la|les|avec|pour|et|au|moins|"
    r"minimum|min|bonne?|livraison|en|à|l|d|mon|ma|i|m|am|need|want|looking|for|a|an|the|with|"
    r"and|good|delivery|to|in|at|least|ich|suche|einen?|mit|und|für|zum|gutem|guter|lieferung|"
    r"nach|mindestens|pas|cher|cheap|günstige[rsn]?"
)


class ExtractedRequest(BaseModel):
    """Schema Claude fills in."""

    search_terms: str
    category: str
    max_budget: float | None
    min_ram_gb: int | None
    min_storage_gb: int | None
    storage_type: Literal["SSD", "HDD"] | None
    condition: Literal["new", "refurbished", "used"] | None
    delivery_country: Literal["BE", "FR", "NL", "DE"] | None
    use_case: str | None
    brands: list[str]
    excluded_brands: list[str]
    priorities: list[Priority]

    def to_request(self, raw_query: str) -> CustomerRequest:
        constraint_fields = set(HardConstraints.model_fields)
        return CustomerRequest(
            raw_query=raw_query,
            hard_constraints=HardConstraints(**self.model_dump(include=constraint_fields)),
            **self.model_dump(exclude=constraint_fields),
        )


def _search_word(pattern: str, text: str) -> bool:
    return re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text) is not None


def _first_match(table: dict[str, str], text: str) -> str | None:
    return next((key for key, pattern in table.items() if _search_word(pattern, text)), None)


def parse_amount(value: str) -> float:
    compact = re.sub(r"\s", "", value)
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", compact):
        return float(re.sub(r"[.,]", "", compact))
    return float(compact.replace(",", "."))


class RequestAnalyzer:
    """Parses a user query into a validated CustomerRequest."""

    def analyze(self, raw_query: str) -> CustomerRequest:
        extracted = parse_structured(REQUEST_ANALYSIS_PROMPT, raw_query, ExtractedRequest)
        if extracted is not None:
            logger.info("Request analyzed via Claude.")
            return extracted.to_request(raw_query)
        logger.info("Request analyzed via regex fallback.")
        return self.analyze_offline(raw_query)

    def analyze_offline(self, raw_query: str) -> CustomerRequest:
        text = raw_query.lower().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        excluded = self._excluded_brands(text)
        brands = [b for b in find_brands(text) if b not in excluded]
        category = _first_match(_CATEGORIES, text) or "other"

        return CustomerRequest(
            raw_query=raw_query,
            search_terms=self._search_terms(text, category, brands, excluded),
            category=category,
            hard_constraints=HardConstraints(
                max_budget=self._extract_budget(text),
                min_ram_gb=self._extract_size(
                    text, r"ram|mémoire|memory|arbeitsspeicher|رام", pick=min
                ),
                min_storage_gb=self._extract_size(
                    text, r"ssd|hdd|stockage|storage|speicher|disque|تخزين", pick=max
                ),
                storage_type="SSD" if _search_word("ssd", text) else None,
                condition=_first_match(_CONDITIONS, text),
                delivery_country=_first_match(_COUNTRIES, text),
            ),
            priorities=[k for k, p in _PRIORITIES.items() if _search_word(p, text)],
            brands=brands,
            excluded_brands=excluded,
            use_case=_first_match(_USE_CASES, text),
        )

    def _extract_budget(self, text: str) -> float | None:
        for pattern in (
            rf"{_BUDGET_WORDS}\D{{0,25}}?{_AMOUNT}\s*{_CURRENCY}",
            rf"{_AMOUNT}\s*{_CURRENCY}",
            rf"(?:budget|ميزانية)\D{{0,25}}?{_AMOUNT}(?!\s*{_UNIT})",
        ):
            match = re.search(pattern, text)
            if match:
                return parse_amount(match.group(1))
        return None

    def _extract_size(self, text: str, keywords: str, pick) -> int | None:
        sizes = []
        for pattern in (
            rf"(\d+)\s*{_UNIT}\s*(?:de\s+|of\s+)?(?<!\w)(?:{keywords})(?!\w)",
            rf"(?<!\w)(?:{keywords})\s*(?:de\s+|d'|von\s+)?(?:au moins|minimum|min\.?|>=?)?\s*(\d+)\s*{_UNIT}",
        ):
            for number, unit in re.findall(pattern, text):
                sizes.append(int(number) * (1024 if unit in ("to", "tb", "تيرا") else 1))
        return pick(sizes) if sizes else None

    def _excluded_brands(self, text: str) -> list[str]:
        negated = re.findall(
            r"(?<!\w)(?:pas de|pas d'|sans|sauf|not|no|except|without|kein\w*|ohne|بدون)\s+(\w+)", text
        )
        return find_brands(" ".join(negated))

    def _search_terms(
        self, text: str, category: str, brands: list[str], excluded: list[str]
    ) -> str:
        if re.search(r"[\u0600-\u06ff]", text):
            latin = re.findall(r"[a-z][a-z0-9+-]*", text)
            product = [category] if category != "other" else []
            terms = " ".join(dict.fromkeys(product + [b.lower() for b in brands] + latin))
            return terms or text

        cleaned = re.sub(rf"{_BUDGET_WORDS}\D{{0,25}}?{_AMOUNT}\s*{_CURRENCY}?(?!\s*{_UNIT})", " ", text)
        cleaned = re.sub(rf"{_AMOUNT}\s*{_CURRENCY}(?:\s*max\w*)?", " ", cleaned)
        for pattern in (
            *_COUNTRIES.values(),
            _PRIORITIES["battery"],
            _PRIORITIES["reviews"],
            r"budget|max(?:imum|imal)?",
            *(re.escape(brand.lower()) for brand in excluded),
        ):
            cleaned = re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", " ", cleaned)
        words = re.findall(r"[\w+-]+", cleaned)
        kept = [w for w in words if not re.fullmatch(_FILLER, w)]
        return " ".join(kept[:12]) or text.strip()
