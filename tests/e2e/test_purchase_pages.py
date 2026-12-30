"""Purchase screens, opened through the real entry point."""

import pytest

from qavyn.application.use_cases.purchase_products import CheckoutManager
from qavyn.config.translations import LANGUAGES, T, t
from qavyn.domain.entities.order import CartItem, OrderStatus, PurchaseRequest
from qavyn.infrastructure.external.merchants.redirect_adapter import RedirectAdapter
from tests.e2e.test_ui_pages import _result, offers, open_page, shown  # noqa: F401 (offers is a fixture)
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore

CART, ORDERS = "views/cart.py", "views/orders.py"


def fill(**changes):
    PurchaseStore().add({"offer_id": "a", "name": "Phone <b>X</b>", "seller_name": "Shop", "total_price": 105.0,
                         "shipping_cost": 5.0, "url": "https://shop.example/a", **changes})


def redirected():
    store = PurchaseStore()
    manager = CheckoutManager(store, adapters=[RedirectAdapter()])
    checkout = manager.prepare(PurchaseRequest(items=store.cart(), sandbox=False, postal_code="1000"))
    return manager.execute(checkout.id, manager.authorize(checkout.id, checkout.fingerprint).id)


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_sandbox_purchase_from_cart_to_order(lang):
    MemoryStore().set_preferences({"lang": lang, "postal_code": "1000"})
    fill()
    app = open_page(CART)
    app.button(key="prepare_0").click().run()
    assert not app.exception and "SANDBOX" in shown(app) and "<b>X" not in shown(app)
    assert app.button(key="authorize").disabled and PurchaseStore().orders() == []
    app.checkbox[0].check().run()
    app.button(key="authorize").click().run()
    assert not app.exception and "SANDBOX-" in shown(app)
    assert [o.status for o in PurchaseStore().orders()] == ["confirmed"]
    app = app.switch_page(ORDERS).run()
    assert not app.exception and t("order_confirmed", lang) in shown(app) and "SANDBOX" in shown(app)


def test_changing_the_cart_cancels_the_prepared_purchase():
    MemoryStore().set_preferences({"postal_code": "1000"})
    fill()
    app = open_page(CART)
    app.button(key="prepare_0").click().run()
    PurchaseStore().set_quantity("a", 2)
    app.run()
    assert not any(b.key == "authorize" for b in app.button) and app.button(key="prepare_0")


def test_blocked_purchase_offers_no_authorization():
    fill()
    app = open_page(CART)
    app.button(key="prepare_0").click().run()
    assert not app.exception and app.error and not any(b.key == "authorize" for b in app.button)


def test_quantity_and_removal():
    fill()
    app = open_page(CART)
    app.number_input(key="qty_a").set_value(3).run()
    assert PurchaseStore().cart()[0].quantity == 3 and "300.00" in shown(app)
    app.button(key="remove_a").click().run()
    assert not app.exception and PurchaseStore().cart() == []


def test_redirected_purchase_is_shown_as_not_verified():
    fill()
    order = redirected()
    app = open_page(ORDERS)
    assert not app.exception and t("order_redirected", "fr") in shown(app) and t("order_confirmed", "fr") not in shown(app)
    app.button(key="bought_0").click().run()
    assert not app.exception and PurchaseStore().order(order.id).status == "declared"
    for page in ("views/insights.py", "views/dashboard.py"):
        app = app.switch_page(page).run()
        assert not app.exception
    assert "900.00" in shown(app)  # the shipping could not be checked: it is not counted


def test_product_card_adds_to_the_cart():
    app = open_page("views/dashboard.py", current_result=_result())
    next(b for b in app.button if b.key.endswith("_cart")).click().run()
    assert not app.exception and len(PurchaseStore().cart()) == 1


def test_limits_are_saved_and_used():
    app = open_page("views/preferences.py")
    next(n for n in app.number_input if n.label == t("limit_order", "fr")).set_value(50.0)
    next(b for b in app.button if b.label == t("save", "fr")).click().run()
    assert not app.exception and MemoryStore().preferences()["limit_order"] == 50.0


def test_every_status_and_reason_has_a_text():
    import re
    from pathlib import Path

    statuses = OrderStatus.__args__
    assert all(f"order_{s}" in T and f"order_{s}_help" in T for s in statuses)
    root = Path(__file__).resolve().parents[2] / "src/qavyn"
    code = "".join(p.read_text("utf-8") for folder in ("application", "domain", "infrastructure", "security", "ai") for p in (root / folder).rglob("*.py"))
    reasons = set(re.findall(r'(?:PurchaseRefused|AdapterError)\("(\w+)"\)', code))
    assert len(reasons) > 8 and [r for r in reasons if f"reason_{r}" not in T] == []
    checks = set(re.findall(r'Check\(\s*key="(\w+)"', code))
    assert len(checks) > 8 and [c for c in checks if f"check_{c}" not in T] == []
