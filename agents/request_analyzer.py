"""Step 1 — Extract structured criteria from a natural-language query."""

from models.customer_request import CustomerRequest, HardConstraints, Preferences


class RequestAnalyzer:
    """Parses a user query into a validated CustomerRequest.

    For the MVP this uses keyword extraction.
    A future version can delegate to a LLM for richer understanding.
    """

    CONDITION_KEYWORDS = {"neuf": "new", "new": "new", "reconditionné": "refurbished", "occasion": "used"}
    USE_CASE_KEYWORDS = ["programmer", "gaming", "bureautique", "photo", "video", "étudiant"]

    def analyze(self, raw_query: str) -> CustomerRequest:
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
