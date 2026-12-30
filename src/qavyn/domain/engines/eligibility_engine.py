"""Step 4 — Rule-Based Agent: deterministic eligibility filter."""

from qavyn.domain.entities.product import NormalizedProduct, FilterResult
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest


class RuleBasedAgent:
    """Applies hard constraints to decide if a product is eligible.

    Does NOT rank products — only answers 'eligible or not' with reasons.
    """

    def filter(self, product: NormalizedProduct, request: CustomerRequest) -> FilterResult:
        reasons: list[str] = []
        constraints = request.hard_constraints

        if constraints.max_budget is not None:
            total = product.total_price if product.total_price is not None else product.price
            if total > constraints.max_budget:
                reasons.append(
                    f"Budget exceeded: {total:.2f} EUR > {constraints.max_budget:.2f} EUR"
                )

        if constraints.min_ram_gb is not None and product.ram_gb is not None:
            if product.ram_gb < constraints.min_ram_gb:
                reasons.append(
                    f"RAM insufficient: {product.ram_gb} GB < {constraints.min_ram_gb} GB"
                )

        if constraints.min_storage_gb is not None and product.storage_gb is not None:
            if product.storage_gb < constraints.min_storage_gb:
                reasons.append(
                    f"Storage insufficient: {product.storage_gb} GB < {constraints.min_storage_gb} GB"
                )

        if constraints.storage_type and product.storage_type:
            if product.storage_type.upper() != constraints.storage_type.upper():
                reasons.append(
                    f"Storage type mismatch: {product.storage_type} != {constraints.storage_type}"
                )

        if constraints.condition and product.condition:
            if product.condition.lower() != constraints.condition.lower():
                reasons.append(
                    f"Condition mismatch: {product.condition} != {constraints.condition}"
                )

        if constraints.delivery_country and product.delivery_country:
            if product.delivery_country.upper() != constraints.delivery_country.upper():
                reasons.append(
                    f"Delivery not available: {product.delivery_country} != {constraints.delivery_country}"
                )

        if request.brands and not self._matches(product, request.brands):
            reasons.append(f"Brand mismatch: {product.brand or '?'} != {', '.join(request.brands)}")
        if request.excluded_brands and self._matches(product, request.excluded_brands):
            reasons.append(f"Excluded brand: {product.brand or product.name[:30]}")

        return FilterResult(
            product=product,
            eligible=len(reasons) == 0,
            rejection_reasons=reasons,
        )

    @staticmethod
    def _matches(product: NormalizedProduct, brands: list[str]) -> bool:
        known = (product.brand or "").lower()
        name = product.name.lower()
        return any(b.lower() == known or b.lower() in name for b in brands)

    def filter_all(
        self, products: list[NormalizedProduct], request: CustomerRequest
    ) -> tuple[list[FilterResult], list[FilterResult]]:
        accepted: list[FilterResult] = []
        rejected: list[FilterResult] = []
        for product in products:
            result = self.filter(product, request)
            if result.eligible:
                accepted.append(result)
            else:
                rejected.append(result)
        return accepted, rejected
