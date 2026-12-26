"""Entry points of the cart page: prepare a purchase, authorize it, or give it up."""

import uuid
from typing import Callable

from checkout.checkout_manager import CheckoutManager
from models.agent_contracts import AgentEvent, OrchestrationPlan, ShoppingResponse
from models.order import CheckoutSession, Order, PurchaseRequest, now
from models.shopping_context import ShoppingContext
from orchestration.orchestrator import PURCHASE_THREAD, Orchestrator, Unfinished
from tools.memory_store import MemoryStore
from tools.purchase_store import PurchaseStore


class PurchaseWorkflow:
    def __init__(self, store: MemoryStore, on_event: Callable[[AgentEvent], None] | None = None):
        self.store = store
        self.orchestrator = Orchestrator(store, on_event)

    def pending(self) -> Unfinished | None:
        """The purchase waiting for an authorization, even after a restart. Forgotten once expired."""
        saved = self.orchestrator.unfinished(purchases=True)
        if saved and not (saved.pause and saved.context.checkout and now() < saved.context.checkout.expires_at):
            self.orchestrator.forget(saved.thread)
            return None
        return saved

    def prepare(self, request: PurchaseRequest, lang: str = "fr") -> ShoppingResponse:
        """Run the checkout agent. The workflow then waits, unless a check blocks the purchase."""
        self.give_up()
        context = ShoppingContext(query="checkout", lang=lang, preferences=self.store.preferences(), purchase=request)
        response, _ = self.orchestrator.start(
            context, OrchestrationPlan(agents=["checkout_agent"]), PURCHASE_THREAD + uuid.uuid4().hex
        )
        return response

    def authorize(self, checkout: CheckoutSession) -> Order:
        """The person agreed to exactly this purchase: record it, execute it, follow it. Raises PurchaseRefused."""
        purchases = PurchaseStore(self.store.path)
        authorization = CheckoutManager(purchases, self.store.preferences()).authorize(checkout.id, checkout.fingerprint)
        saved = self.pending()
        if saved and saved.context.checkout.id == checkout.id:
            response, _ = self.orchestrator.resume(saved, {"authorization": authorization.id})
            if response.order:
                return response.order
        # Refused on the way, or no longer waiting: the manager says why, or returns the order already made.
        return CheckoutManager(purchases, self.store.preferences()).execute(checkout.id, authorization.id)

    def refresh(self, order: Order) -> Order:
        """Ask the merchant for news of an order, through the order agent."""
        context = ShoppingContext(query="order", preferences=self.store.preferences(), order=order)
        orchestrator = Orchestrator(self.store, self.orchestrator.on_event, save_progress=False)
        response, _ = orchestrator.start(context, OrchestrationPlan(agents=["order_agent"]))
        return response.order or order

    def give_up(self) -> None:
        while saved := self.orchestrator.unfinished(purchases=True):
            self.orchestrator.forget(saved.thread)
