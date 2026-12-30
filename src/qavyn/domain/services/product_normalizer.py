"""Step 3 — Normalize raw products and deduplicate."""

from qavyn.domain.entities.product import Product, NormalizedProduct


class ProductNormalizer:
    """Converts raw Product records into NormalizedProduct with uniform fields."""

    def normalize(self, product: Product) -> NormalizedProduct:
        specs = product.specs
        missing: list[str] = []

        ram_gb = specs.get("ram_gb")
        storage_gb = specs.get("storage_gb")
        storage_type = specs.get("storage_type")
        cpu = specs.get("cpu")
        battery_hours = specs.get("battery_hours")

        if ram_gb is None:
            missing.append("ram_gb")
        if storage_gb is None:
            missing.append("storage_gb")
        if battery_hours is None:
            missing.append("battery_hours")
        if product.warranty_months is None:
            missing.append("warranty_months")
        if product.shipping_cost is None:
            missing.append("shipping_cost")

        total_price = product.price + (product.shipping_cost or 0)

        return NormalizedProduct(
            **product.model_dump(),
            ram_gb=ram_gb,
            storage_gb=storage_gb,
            storage_type=storage_type,
            cpu=cpu,
            battery_hours=battery_hours,
            total_price=total_price,
            missing_fields=missing,
        )

    def normalize_all(self, products: list[Product]) -> list[NormalizedProduct]:
        normalized = [self.normalize(p) for p in products]
        return self.deduplicate(normalized)

    def deduplicate(self, products: list[NormalizedProduct]) -> list[NormalizedProduct]:
        """Keep the cheapest offer of each product, for example across several searches."""
        return self._deduplicate(products)

    def _deduplicate(self, products: list[NormalizedProduct]) -> list[NormalizedProduct]:
        seen: dict[str, NormalizedProduct] = {}
        result: list[NormalizedProduct] = []

        for p in products:
            key = self._dedup_key(p)
            if key in seen:
                existing = seen[key]
                existing_total = existing.total_price or existing.price
                current_total = p.total_price or p.price
                if current_total < existing_total:
                    existing.duplicate_of = p.offer_id
                    p.duplicate_of = None
                    seen[key] = p
                    result = [x for x in result if self._dedup_key(x) != key]
                    result.append(p)
                else:
                    p.duplicate_of = existing.offer_id
            else:
                seen[key] = p
                result.append(p)

        return result

    def _dedup_key(self, p: NormalizedProduct) -> str:
        brand = (p.brand or "").lower().strip()
        model = (p.model or "").lower().strip()
        condition = (p.condition or "").lower().strip()
        return f"{brand}|{model}|{p.ram_gb}|{p.storage_gb}|{condition}"
