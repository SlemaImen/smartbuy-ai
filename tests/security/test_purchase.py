"""Cart, limits, authorization, merchants and orders. No network: merchants are simulated."""

import json
import sqlite3
from contextlib import closing
from datetime import timedelta

import pytest

from qavyn.ai.orchestration.orchestrator import Orchestrator
from qavyn.application.dto.agent_result import OrchestrationPlan
from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.services.shopping_stats import budget, spending
from qavyn.application.use_cases import search_products
from qavyn.application.use_cases.manage_cart import by_seller, grand_total
from qavyn.application.use_cases.manage_orders import OrderManager
from qavyn.application.use_cases.purchase_products import CheckoutManager
from qavyn.application.workflows.purchase_workflow import PurchaseWorkflow
from qavyn.domain.entities.order import CartItem, Order, PurchaseRequest, now
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.external.merchants.payment_service import hosted_url
from qavyn.infrastructure.external.merchants.redirect_adapter import RedirectAdapter
from qavyn.infrastructure.external.merchants.shopify_adapter import ShopifyAdapter
from qavyn.infrastructure.external.serpapi import google_shopping as google
from qavyn.infrastructure.external.shopify import shopify_client
from qavyn.infrastructure.external.shopify.shopify_client import ShopifyClient
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.security.audit import AuditLogger
from qavyn.security.spending_limits import SpendingLimits, committed
from tests.fakes import fake_search

DOMAIN = "demo.myshopify.com"


def item(**changes):
    return CartItem(**{
        "offer_id": "a", "name": "Phone", "seller": "Shop", "url": "https://shop.example/a",
        "unit_price": 100.10, "shipping_cost": 5.0, **changes,
    })


def request(*items, **changes):
    return PurchaseRequest(**{"items": list(items) or [item()], "postal_code": "1000", **changes})


@pytest.fixture
def store():
    return PurchaseStore()


def buy(manager, asked):
    checkout = manager.prepare(asked)
    return manager.execute(checkout.id, manager.authorize(checkout.id, checkout.fingerprint).id)


def refused(call, *args):
    with pytest.raises(PurchaseRefused) as caught:
        call(*args)
    return caught.value.reason


def status_of(checkout, key):
    return next(c.status for c in checkout.checks if c.key == key)


# ── Cart ────────────────────────────────────────────────────────────────

def test_cart_quantities_and_totals_survive_a_restart(store):
    product = {"offer_id": "a", "name": "Phone", "seller_name": "Shop", "total_price": 0.3, "shipping_cost": 0.2}
    for _ in range(12):
        store.add(product)
    store.add({**product, "offer_id": "b", "seller_name": "Other", "shipping_cost": None})
    items = PurchaseStore().cart()
    assert [i.quantity for i in items] == [10, 1]
    first, other = by_seller(items)
    assert (first.subtotal, first.total, other.shipping) == (1.0, 1.2, None)
    assert grand_total([first, other]) == (1.5, False)
    store.set_quantity("a", 3)
    store.remove("b")
    assert [(i.offer_id, i.quantity) for i in store.cart()] == [("a", 3)]
    with pytest.raises(ValueError):
        store.set_quantity("a", 0)


# ── Sandbox ─────────────────────────────────────────────────────────────

def test_sandbox_purchase_is_confirmed_marked_and_free(store):
    store.add({"offer_id": "a", "name": "Phone", "seller_name": "Shop", "total_price": 105.1, "shipping_cost": 5.0})
    order = buy(CheckoutManager(store), request(*store.cart()))
    assert order.status == "confirmed" and order.simulated and order.reference.startswith("SANDBOX-")
    assert order.amount == 105.1 and store.cart() == []
    assert committed(store.orders(), simulated=False) == 0 and spending(store.orders()).total == 0


@pytest.mark.parametrize("outcome", ["declined", "error"])
def test_failed_payment_is_never_an_order_and_keeps_the_cart(store, outcome):
    store.add({"offer_id": "a", "name": "Phone", "seller_name": "Shop", "total_price": 100.1})
    order = buy(CheckoutManager(store), request(*store.cart(), outcome=outcome))
    assert (order.status, order.reason, order.reference) == ("failed", f"payment_{outcome}", None)
    assert len(store.cart()) == 1
    # A failure does not prevent another try.
    assert buy(CheckoutManager(store), request(*store.cart())).status == "confirmed"


# ── Authorization ───────────────────────────────────────────────────────

def test_nothing_is_bought_without_an_authorization(store):
    manager = CheckoutManager(store)
    checkout, other = manager.prepare(request()), manager.prepare(request(item(offer_id="b")))
    foreign = manager.authorize(other.id, other.fingerprint)
    assert refused(manager.execute, checkout.id, "invented") == "not_authorized"
    assert refused(manager.execute, checkout.id, foreign.id) == "not_authorized"
    assert refused(manager.execute, "invented", foreign.id) == "unknown_checkout"
    assert store.orders() == []


def test_authorization_is_for_what_was_on_screen(store):
    manager = CheckoutManager(store)
    before = manager.prepare(request())
    for change in ({"unit_price": 99.0}, {"quantity": 2}, {"offer_id": "z"}, {"shipping_cost": 6.0}):
        after = manager.prepare(request(item(**change)))
        assert refused(manager.authorize, after.id, before.fingerprint) == "changed"


def test_checkout_modified_after_the_agreement_is_refused(store):
    manager = CheckoutManager(store)
    checkout = manager.prepare(request())
    agreed = manager.authorize(checkout.id, checkout.fingerprint)
    checkout.items[0].unit_price = 1.0
    with closing(sqlite3.connect(store.path)) as db, db:
        db.execute("UPDATE checkouts SET data = ?", (checkout.model_dump_json(),))
    assert refused(manager.execute, checkout.id, agreed.id) == "changed"


def test_authorization_and_checkout_expire(store):
    at = [now()]
    manager = CheckoutManager(store, clock=lambda: at[0])
    checkout = manager.prepare(request())
    agreed = manager.authorize(checkout.id, checkout.fingerprint)
    at[0] += timedelta(minutes=6)
    assert refused(manager.execute, checkout.id, agreed.id) == "expired"
    at[0] += timedelta(minutes=10)
    assert refused(manager.authorize, checkout.id, checkout.fingerprint) == "expired"


def test_authorization_works_once(store):
    manager = CheckoutManager(store)
    checkout = manager.prepare(request())
    agreed = manager.authorize(checkout.id, checkout.fingerprint)
    first = manager.execute(checkout.id, agreed.id)
    assert manager.execute(checkout.id, agreed.id).id == first.id and len(store.orders()) == 1
    assert store.use_authorization(agreed.id) is False


def test_same_purchase_twice_is_blocked_for_a_while(store):
    at = [now()]
    manager = CheckoutManager(store, clock=lambda: at[0])
    buy(manager, request())
    again = manager.prepare(request())
    assert again.blocked and status_of(again, "duplicate") == "blocked"
    assert refused(manager.authorize, again.id, again.fingerprint) == "blocked"
    assert not manager.prepare(request(item(quantity=2))).blocked
    at[0] += timedelta(minutes=31)
    assert not manager.prepare(request()).blocked


def test_two_open_checkouts_cannot_both_be_executed(store):
    manager = CheckoutManager(store)
    first, second = manager.prepare(request()), manager.prepare(request())
    agreed = [manager.authorize(c.id, c.fingerprint) for c in (first, second)]
    manager.execute(first.id, agreed[0].id)
    assert refused(manager.execute, second.id, agreed[1].id) == "blocked"
    assert len(store.orders()) == 1


def test_purchase_interrupted_while_sending_is_not_sent_again(store):
    manager = CheckoutManager(store)
    checkout = manager.prepare(request())
    agreed = manager.authorize(checkout.id, checkout.fingerprint)

    class PowerCut(BaseException):
        pass

    def cut(*args):
        raise PowerCut
    manager.sandbox.execute = cut
    with pytest.raises(PowerCut):
        manager.execute(checkout.id, agreed.id)
    order = CheckoutManager(store).execute(checkout.id, agreed.id)
    assert (order.status, order.reason, len(store.orders())) == ("unknown", "interrupted", 1)


# ── Limits and address ──────────────────────────────────────────────────

def test_limits_block_only_above_the_exact_amount(store):
    asked = request(item(unit_price=100, shipping_cost=0))
    assert not CheckoutManager(store, {"limit_order": 100}).prepare(asked).blocked
    assert status_of(CheckoutManager(store, {"limit_order": 99.99}).prepare(asked), "limit_order") == "blocked"
    manager = CheckoutManager(store, {"limit_month": 150})
    buy(manager, asked)
    other = manager.prepare(request(item(offer_id="b", unit_price=60, shipping_cost=0)))
    assert status_of(other, "limit_month") == "blocked"


def test_lowering_a_limit_after_the_agreement_blocks_the_purchase(store):
    manager = CheckoutManager(store)
    checkout = manager.prepare(request())
    agreed = manager.authorize(checkout.id, checkout.fingerprint)
    assert refused(CheckoutManager(store, {"limit_order": 50}).execute, checkout.id, agreed.id) == "blocked"


def test_default_limits_exist_and_zero_does_not_remove_them():
    limits = SpendingLimits.from_preferences({"limit_order": 0, "limit_month": None})
    assert (limits.per_order, limits.per_month) == (500, 1000)


@pytest.mark.parametrize("country, postal, ok", [
    ("BE", "1000", True), ("BE", "75001", False), ("FR", "75001", True), ("NL", "1012 AB", True), ("DE", "", False),
])
def test_address(store, country, postal, ok):
    checkout = CheckoutManager(store).prepare(request(country=country, postal_code=postal))
    assert checkout.blocked is not ok


def test_one_merchant_at_a_time(store):
    assert refused(CheckoutManager(store).prepare, request(item(), item(offer_id="b", seller="Other"))) == "several_merchants"


# ── Sellers without automated checkout ──────────────────────────────────

def page(price=100.10, details=("En stock",), url="https://shop.example/direct"):
    return {"stores": [{"name": "Shop", "price": price, "total": price, "shipping": 0.0, "url": url, "details": list(details)}]}


def test_unsupported_merchant_is_a_link_never_a_confirmation(store):
    manager = CheckoutManager(store, adapters=[RedirectAdapter(lambda token: page())])
    order = buy(manager, request(item(detail_token="t"), sandbox=False))
    assert (order.mode, order.status) == ("redirect", "redirected") and not order.simulated
    assert order.links[0].url.startswith("https://shop.example/")
    # It may have been paid: it counts in the budget, not in the spending.
    assert budget(store.orders(), SpendingLimits()).committed == order.amount and spending(store.orders()).orders == 0
    orders = OrderManager(store, [])
    assert not orders.can_refresh(order)
    declared = orders.declare(order.id, True, " F-12 ")
    assert (declared.status, declared.reference) == ("declared", "F-12")
    assert spending(store.orders()).declared == order.amount
    assert refused(orders.declare, order.id, False) == "not_declarable"


def test_not_bought_frees_the_budget(store):
    order = buy(CheckoutManager(store, adapters=[RedirectAdapter(lambda t: page())]), request(sandbox=False))
    assert OrderManager(store, []).declare(order.id, False).status == "cancelled"
    assert budget(store.orders(), SpendingLimits()).committed == 0


def test_final_price_is_the_current_one(store):
    manager = CheckoutManager(store, adapters=[RedirectAdapter(lambda token: page(price=120.0))])
    checkout = manager.prepare(request(item(detail_token="t"), sandbox=False))
    assert status_of(checkout, "price_changed") == "warning" and checkout.total == 120.0


def test_unreachable_page_is_said_unknown(store):
    def fail(token):
        raise google.SerpApiError("down")
    checkout = CheckoutManager(store, adapters=[RedirectAdapter(fail)]).prepare(request(item(detail_token="t"), sandbox=False))
    assert {c.key for c in checkout.checks} >= {"price_unknown", "stock_unknown", "shipping_unknown"}


@pytest.mark.parametrize("url", [None, "http://shop.example", "javascript:alert(1)", "https://user:pw@shop.example", "https://"])
def test_only_safe_addresses_receive_a_payment(store, url):
    assert hosted_url(url) is None
    manager = CheckoutManager(store, adapters=[RedirectAdapter()])
    assert refused(manager.prepare, request(item(url=url), sandbox=False)) == "unsupported"


# ── Shopify, with simulated answers ─────────────────────────────────────

class Answer:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data


class Shop:
    """Answers like Shopify's Storefront and Admin APIs."""

    def __init__(self):
        self.price, self.cart_price, self.available, self.order, self.calls = "50.00", "50.00", True, None, []
        self.checkout_url = f"https://{DOMAIN}/cart/c/tok1"

    def post(self, url, json, headers, timeout, allow_redirects):
        self.calls.append((url, headers, json["variables"]))
        assert allow_redirects is False
        variant = {"id": "gid://shopify/ProductVariant/7", "title": "Default Title", "availableForSale": self.available,
                   "price": {"amount": self.price, "currencyCode": "EUR"}}
        if "cartCreate" in json["query"]:
            quantity = sum(line["quantity"] for line in json["variables"]["input"]["lines"])
            return Answer({"data": {"cartCreate": {"userErrors": [], "warnings": [], "cart": {
                "id": "gid://shopify/Cart/tok1?key=secret", "checkoutUrl": self.checkout_url, "totalQuantity": quantity,
                "cost": {"subtotalAmount": {"amount": str(float(self.cart_price) * quantity), "currencyCode": "EUR"}},
            }}}})
        if "/admin/" in url:
            return Answer({"data": {"orders": {"nodes": [self.order] if self.order else []}}})
        if "products(" in json["query"]:
            return Answer({"data": {"products": {"nodes": [{
                "title": "Mug", "vendor": "Acme", "handle": "mug", "onlineStoreUrl": None, "featuredImage": None,
                "variants": {"nodes": [variant]},
            }]}}})
        return Answer({"data": {"product": {"variants": {"nodes": [variant]}}}})

    def paid(self, **changes):
        self.order = {
            "name": "#1001", "test": False, "cancelledAt": None, "cartToken": "tok1", "displayFinancialStatus": "PAID",
            "displayFulfillmentStatus": "FULFILLED",
            "totalPriceSet": {"presentmentMoney": {"amount": "57.50", "currencyCode": "EUR"}},
            "fulfillments": [{"trackingInfo": [{"company": "bpost", "number": "123", "url": "https://track.example/123"}]}],
            **changes,
        }


@pytest.fixture
def shop(monkeypatch):
    shop = Shop()
    monkeypatch.setattr(shopify_client.requests, "post", shop.post)
    return shop


@pytest.fixture
def adapter():
    return ShopifyAdapter(ShopifyClient(DOMAIN, "public", "admin-secret"))


@pytest.fixture
def mug(shop, adapter):
    product = adapter.client.search("mug", "BE")[0]
    return CartItem.from_product({**product.model_dump(mode="json"), "total_price": product.price})


def test_shopify_purchase_is_confirmed_only_by_shopify(store, shop, adapter, mug):
    order = buy(CheckoutManager(store, adapters=[adapter, RedirectAdapter()]), request(mug, sandbox=False))
    assert (order.mode, order.status) == ("shopify", "awaiting_payment") and order.links[0].url == shop.checkout_url
    orders = OrderManager(store, [adapter])
    assert orders.refresh(order).status == "awaiting_payment"
    shop.paid()
    paid = orders.refresh(order)
    assert (paid.status, paid.reference, paid.paid_amount, paid.links) == ("confirmed", "#1001", 57.5, [])
    assert paid.tracking[0].name == "bpost 123" and spending(store.orders()).total == 57.5


@pytest.mark.parametrize("answer, status", [
    ({"displayFinancialStatus": "PENDING"}, "awaiting_payment"), ({"displayFinancialStatus": "AUTHORIZED"}, "awaiting_payment"),
    ({"displayFinancialStatus": "NEW_STATUS"}, "awaiting_payment"), ({"displayFinancialStatus": "REFUNDED"}, "refunded"),
    ({"cancelledAt": "2026-12-01"}, "cancelled"), ({"cartToken": "someone-else"}, "awaiting_payment"),
])
def test_shopify_statuses(store, shop, adapter, mug, answer, status):
    order = buy(CheckoutManager(store, adapters=[adapter]), request(mug, sandbox=False))
    shop.paid(**answer)
    assert OrderManager(store, [adapter]).refresh(order).status == status


def test_shopify_test_order_is_not_spending(store, shop, adapter, mug):
    order = buy(CheckoutManager(store, adapters=[adapter]), request(mug, sandbox=False))
    shop.paid(test=True)
    assert OrderManager(store, [adapter]).refresh(order).simulated and spending(store.orders()).total == 0


def test_shopify_price_changed_at_the_last_moment(store, shop, adapter, mug):
    shop.cart_price = "60.00"
    order = buy(CheckoutManager(store, adapters=[adapter]), request(mug, sandbox=False))
    assert (order.status, order.reason, order.links) == ("failed", "changed", [])


def test_shopify_problems_never_become_orders(store, shop, adapter, mug, monkeypatch):
    manager = CheckoutManager(store, adapters=[adapter])
    shop.available = False
    assert status_of(manager.prepare(request(mug, sandbox=False)), "stock_unavailable") == "blocked"
    shop.available, shop.checkout_url = True, "http://unsafe.example"
    assert buy(manager, request(mug, sandbox=False)).reason == "no_link"
    monkeypatch.setattr(shopify_client.requests, "post", lambda *a, **k: Answer({}, 500))
    assert refused(manager.prepare, request(mug, sandbox=False)) == "merchant_unavailable"


def test_tokens_go_only_where_they_belong(store, shop, adapter, mug):
    order = buy(CheckoutManager(store, adapters=[adapter]), request(mug, sandbox=False))
    OrderManager(store, [adapter]).refresh(order)
    for url, headers, _ in shop.calls:
        assert url.startswith(f"https://{DOMAIN}/")
        assert ("X-Shopify-Access-Token" in headers) is ("/admin/" in url)
    with closing(sqlite3.connect(store.path)) as db:
        dump = "\n".join(db.iterdump())
    assert "admin-secret" not in dump and "key=secret" not in dump


@pytest.mark.parametrize("domain", ["localhost", "a.com/path", "a.com@evil.com", "127.0.0.1", ""])
def test_strange_store_address_is_ignored(monkeypatch, domain):
    monkeypatch.setenv("SHOPIFY_STORE_DOMAIN", domain)
    assert ShopifyClient.from_env() is None


# ── Audit log ───────────────────────────────────────────────────────────

def test_every_step_is_logged_and_unlisted_fields_are_dropped(store):
    order = buy(CheckoutManager(store), request())
    assert [e["event"] for e in store.audit(order.checkout_id)] == ["prepared", "authorized", "executed"]
    AuditLogger(store).record("executed", "x", card_number="4111111111111111", amount=1.0)
    assert store.audit("x")[0]["data"] == {"amount": 1.0} and "4111" not in json.dumps(store.audit())


# ── Agents and workflow ─────────────────────────────────────────────────

def test_purchase_waits_for_the_person_even_after_a_restart():
    memory = MemoryStore()
    response = PurchaseWorkflow(memory).prepare(request())
    assert response.pause.kind == "authorization" and PurchaseStore().orders() == []
    later = PurchaseWorkflow(MemoryStore())
    checkout = later.pending().context.checkout
    order = later.authorize(checkout)
    assert order.status == "confirmed" and later.pending() is None
    assert later.authorize(checkout).id == order.id and len(PurchaseStore().orders()) == 1


def test_blocked_purchase_does_not_wait():
    workflow = PurchaseWorkflow(MemoryStore())
    response = workflow.prepare(request(postal_code=""))
    assert response.pause is None and response.checkout.blocked and workflow.pending() is None


def test_given_up_purchase_is_forgotten():
    workflow = PurchaseWorkflow(MemoryStore())
    workflow.prepare(request())
    workflow.give_up()
    assert workflow.pending() is None


def test_a_word_or_an_invented_id_never_authorizes():
    memory = MemoryStore()
    workflow = PurchaseWorkflow(memory)
    for answer in ("oui", {"authorization": "invented"}, True):
        workflow.prepare(request())
        workflow.orchestrator.resume(workflow.orchestrator.unfinished(purchases=True), answer)
        assert PurchaseStore().orders() == []


def test_the_chat_fills_the_cart_but_never_buys(monkeypatch):
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())
    memory, state = MemoryStore(), ConversationState()
    assistant = ShoppingAssistant(memory)
    assistant.respond("smartphone max 900 euros", state)
    reply = assistant.respond("achète le 1", state)
    assert reply.in_cart and [i.quantity for i in PurchaseStore().cart()] == [1]
    assistant.respond("oui, j'autorise l'achat", state)
    assert PurchaseStore().orders() == [] and PurchaseStore().audit() == []


def test_a_waiting_purchase_is_not_answered_from_the_chat():
    memory = MemoryStore()
    PurchaseWorkflow(memory).prepare(request())
    assert ShoppingAssistant(memory).unfinished() is None
    ShoppingAssistant(memory).respond("oui", ConversationState())
    assert PurchaseStore().orders() == [] and PurchaseWorkflow(memory).pending()


def test_the_chat_tells_about_orders():
    memory, state = MemoryStore(), ConversationState()
    assert ShoppingAssistant(memory).respond("mes commandes", state).orders == []
    buy(CheckoutManager(PurchaseStore()), request())
    assert len(ShoppingAssistant(memory).respond("où est ma commande ?", state).orders) == 1


def test_forged_plan_without_a_request_buys_nothing():
    from qavyn.application.dto.shopping_context import ShoppingContext

    orchestrator = Orchestrator(MemoryStore())
    orchestrator.start(ShoppingContext(query="x"), OrchestrationPlan(agents=["checkout_agent"]))
    assert PurchaseStore().orders() == []


def test_erasing_the_memory_erases_the_purchases(store):
    buy(CheckoutManager(store), request())
    MemoryStore().clear_all()
    assert store.orders() == store.cart() == store.audit() == []


def test_spending_by_month(store):
    def order(n, month, amount, **changes):
        return Order(**{"id": str(n), "checkout_id": str(n), "mode": "redirect", "merchant": "Shop", "status": "declared",
                        "items": [item()], "amount": amount, "created_at": now().replace(year=2026, month=month, day=1), **changes})
    result = spending([order(1, 1, 10.1), order(2, 2, 20.2), order(3, 2, 5, status="redirected"), order(4, 2, 9, mode="sandbox")])
    assert (result.total, result.average, result.by_month) == (30.3, 15.15, {"2026-01": 10.1, "2026-02": 20.2})
