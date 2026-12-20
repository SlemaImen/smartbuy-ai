"""Step 1 — Extract structured criteria from a natural-language query.

Uses an LLM when an API key is configured; falls back to keyword/regex
extraction otherwise, so the pipeline always works offline.
"""

import logging

from models.customer_request import CustomerRequest, HardConstraints, Preferences
from tools.llm_client import chat_completion_json

logger = logging.getLogger(__name__)

REQUEST_ANALYSIS_PROMPT = """\
You are a shopping assistant that extracts structured purchase criteria from a user query.

Return a JSON object with these fields (use null when not mentioned):
{
  "category": "laptop" or "smartphone" or null,
  "max_budget": number or null (in EUR),
  "min_ram_gb": integer or null,
  "min_storage_gb": integer or null,
  "storage_type": "SSD" or "HDD" or null,
  "condition": "new" or "refurbished" or "used" or null,
  "delivery_country": ISO 2-letter code or null,
  "use_case": string or null (e.g. "programming", "gaming", "office"),
  "priority_price": float 0-1 (default 0.3),
  "priority_performance": float 0-1 (default 0.3),
  "priority_reviews": float 0-1 (default 0.2),
  "priority_battery": float 0-1 (default 0.1),
  "priority_warranty": float 0-1 (default 0.1)
}

Adjust priority weights based on the user's intent:
- Gaming/performance users: boost priority_performance
- Budget-conscious users: boost priority_price
- Travelers: boost priority_battery
- Professional use: boost priority_warranty

Return ONLY the JSON, no explanations."""


class RequestAnalyzer:
    """Parses a user query into a validated CustomerRequest.

    Tries LLM first for richer understanding, falls back to regex.
    """

    CONDITION_KEYWORDS = {"neuf": "new", "new": "new", "reconditionné": "refurbished", "occasion": "used"}
    USE_CASE_KEYWORDS = ["programmer", "programming", "gaming", "bureautique", "office", "photo", "video", "étudiant"]

    def analyze(self, raw_query: str) -> CustomerRequest:
        result = self._try_llm(raw_query)
        if result is not None:
            logger.info("Request analyzed via LLM.")
            return result
        logger.info("Request analyzed via regex fallback.")
        return self._regex_fallback(raw_query)

    def _try_llm(self, raw_query: str) -> CustomerRequest | None:
        data = chat_completion_json(REQUEST_ANALYSIS_PROMPT, raw_query)
        if data is None:
            return None
        try:
            hard = HardConstraints(
                max_budget=data.get("max_budget"),
                min_ram_gb=data.get("min_ram_gb"),
                min_storage_gb=data.get("min_storage_gb"),
                storage_type=data.get("storage_type"),
                condition=data.get("condition"),
                delivery_country=data.get("delivery_country"),
            )
            prefs = Preferences(
                priority_price=data.get("priority_price", 0.3),
                priority_performance=data.get("priority_performance", 0.3),
                priority_reviews=data.get("priority_reviews", 0.2),
                priority_battery=data.get("priority_battery", 0.1),
                priority_warranty=data.get("priority_warranty", 0.1),
            )
            return CustomerRequest(
                raw_query=raw_query,
                category=data.get("category") or "laptop",
                hard_constraints=hard,
                preferences=prefs,
                use_case=data.get("use_case"),
            )
        except Exception as exc:
            logger.warning("LLM analysis produced invalid data: %s", exc)
            return None

    def _regex_fallback(self, raw_query: str) -> CustomerRequest:
        query_lower = raw_query.lower()

        hard = HardConstraints()
        prefs = Preferences()

        hard.max_budget = self._extract_budget(query_lower)
        hard.min_ram_gb = self._extract_min_int(query_lower, ["ram"], "go")
        hard.min_storage_gb = self._extract_min_int(query_lower, ["ssd", "stockage", "storage"], "go")
        if "ssd" in query_lower:
            hard.storage_type = "SSD"
        hard.condition = self._extract_condition(query_lower)
        hard.delivery_country = self._extract_country(query_lower)

        use_case = self._extract_use_case(query_lower)

        return CustomerRequest(
            raw_query=raw_query,
            category="laptop",
            hard_constraints=hard,
            preferences=prefs,
            use_case=use_case,
        )

    def _extract_budget(self, text: str) -> float | None:
        import re
        patterns = [
            r"budget\s*(?:max(?:imal|imum)?)?\s*(?:de\s+)?(\d[\d\s]*)\s*[€e]",
            r"(\d[\d\s]*)\s*[€e]\s*max",
            r"moins\s+de\s+(\d[\d\s]*)\s*[€e]",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return float(match.group(1).replace(" ", ""))
        return None

    def _extract_min_int(self, text: str, keywords: list[str], unit: str) -> int | None:
        import re
        for kw in keywords:
            patterns = [
                rf"(?:au\s+moins|minimum|min\.?|>=?)\s*(\d+)\s*{unit}\s*(?:de\s+)?{kw}",
                rf"{kw}\s*(?:de\s+)?(?:au\s+moins|minimum|min\.?|>=?)?\s*(\d+)\s*{unit}",
                rf"(\d+)\s*{unit}\s*(?:de\s+)?{kw}",
            ]
            for pattern in patterns:
                match = re.search(pattern, text)
                if match:
                    return int(match.group(1))
        return None

    def _extract_condition(self, text: str) -> str | None:
        for keyword, value in self.CONDITION_KEYWORDS.items():
            if keyword in text:
                return value
        return None

    def _extract_country(self, text: str) -> str | None:
        country_map = {
            "belgique": "BE", "belgium": "BE",
            "france": "FR",
            "pays-bas": "NL", "netherlands": "NL",
            "allemagne": "DE", "germany": "DE",
        }
        for keyword, code in country_map.items():
            if keyword in text:
                return code
        return None

    def _extract_use_case(self, text: str) -> str | None:
        for kw in self.USE_CASE_KEYWORDS:
            if kw in text:
                return kw
        return None
