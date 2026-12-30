"""The dashboard only says what the data supports."""

from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.ai_insights import insight_cards
from qavyn.presentation.streamlit.components.price_intelligence import _offers_html, cheaper_sellers
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore


def product(rank=1, price=650.0, **values):
    return {
        "offer_id": f"p{rank}", "rank": rank, "name": f"Phone {rank}", "total_price": price, "shipping_cost": None, "seller_name": "Shop",
        "url": None, "review_score": 4.6, "review_count": 200, "specs": {}, "unknown_criteria": ["battery"],
        "breakdown": {"price": 50.0, "performance": 80.0, "reviews": 90.0, "battery": 0.0, "warranty": 60.0}, **values,
    }


def page(*stores):
    return {"stores": [{"name": name, "price": price, "total": price, "shipping": None} for name, price in stores]}


def titles(products, budget=None):
    result = {"recommendations": products, "request": {"hard_constraints": {"max_budget": budget}}}
    return [title for _, title, _, _ in insight_cards(result, "en")]


def test_budget_card_needs_a_budget_that_is_kept():
    assert t("ins_budget", "en") in titles([product()], 900)
    assert t("ins_budget", "en") not in titles([product()])
    assert t("ins_budget", "en") not in titles([product()], 600)


def test_best_value_needs_two_products():
    assert t("ins_value", "en") not in titles([product()])
    assert t("ins_value", "en") in titles([product(), product(2, 300.0)])


def test_savings_come_from_other_sellers_only():
    pages = {"p1": page(("Shop", 650.0), ("Other", 600.0))}
    assert [(s["seller"], s["saving"]) for s in cheaper_sellers([product()], pages)] == [("Other", 50.0)]
    assert cheaper_sellers([product()], {}) == []
    assert cheaper_sellers([product()], {"p1": page(("Shop", 650.0), ("Other", 700.0))}) == []


def test_third_party_names_are_escaped():
    html = _offers_html([product(name="<script>x</script>", url="javascript:alert(1)"), product(2)], "en")
    assert "<script>" not in html and "javascript:" not in html


def test_repeated_search_is_listed_once():
    store = MemoryStore()
    for query in ("Phone", "laptop", "phone "):
        store.add_search(query, {"recommendations": []})
    assert [s["query"] for s in store.recent_searches()] == ["phone ", "laptop"]
    assert len(store.history()) == 3
