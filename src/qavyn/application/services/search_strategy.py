"""Decide which searches a request needs, and how to widen them when nothing is found."""

from pydantic import BaseModel

from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

# Every search is a paid request.
MAX_PARALLEL = 3


class SearchTask(BaseModel):
    terms: str
    # Shop or brand this search is about; None for a general search.
    label: str | None = None


def plan_searches(request: CustomerRequest) -> list[SearchTask]:
    """One search per shop the person named, else one per brand, else a single one."""
    terms = request.search_terms or request.raw_query
    if request.stores:
        return [SearchTask(terms=f"{terms} {store}", label=store) for store in request.stores[:MAX_PARALLEL]]
    if 2 <= len(request.brands) <= MAX_PARALLEL:
        names = {brand.lower() for brand in request.brands}
        product = " ".join(word for word in terms.split() if word.lower() not in names)
        return [SearchTask(terms=f"{product} {brand}".strip(), label=brand) for brand in request.brands]
    return [SearchTask(terms=terms)]


def broaden(request: CustomerRequest) -> str | None:
    """Shorter search terms, or None when they are already general."""
    words = (request.search_terms or request.raw_query).split()
    if len(words) <= 2:
        return None
    kept = words[:max(2, len(words) // 2)]
    lowered = " ".join(kept).lower()
    return " ".join([*kept, *(b for b in request.brands if b.lower() not in lowered)])
