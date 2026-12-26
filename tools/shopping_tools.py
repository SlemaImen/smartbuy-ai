"""SmolAgents tools of the specialized agents.

Each factory binds a tool to the shared context of one request. The tools take no product as
argument: they read the context, call a service, and return a short report.
"""

from datetime import datetime, timezone
from typing import Any

from smolagents import Tool, tool

from config.stores import sold_by
from models.agent_contracts import AgentReport
from models.product import FilterResult
from models.shopping_context import ShoppingContext, UnknownProduct
from services.price_analysis import analyze_prices
from services.product_comparison import MAX_COMPARED, compare, highlights
from services.product_evaluation import evaluate
from services.product_research_agent import ProductResearchAgent
from services.product_search import find_products
from services.recommendation_builder import RecommendationBuilder
from services.rule_based_agent import RuleBasedAgent
from services.smart_value import rank_by_smart_value
from services.trust_analysis import assess_trust, find_store
from tools.serpapi_google_shopping import SerpApiError

DEFAULT_COMPARED = 3


def _report(context: ShoppingContext, agent: str, **values: Any) -> str:
    report = AgentReport(agent=agent, **values)
    context.reports.append(report)
    return report.model_dump_json()


def search_tool(context: ShoppingContext) -> Tool:
    @tool
    def search_offers() -> str:
        """Search live offers for the structured request, then normalize and deduplicate them."""
        outcome = find_products(context.effective_request)
        context.search_status, context.search_notice = outcome.status, outcome.notice
        context.found = outcome.products
        incomplete = sum(bool(p.missing_fields) for p in outcome.products)
        return _report(
            context, "search_agent", status="ok" if outcome.products else "empty",
            summary=outcome.notice or f"{len(outcome.products)} offers, {incomplete} with missing data",
            data={"found": len(outcome.products), "incomplete": incomplete, "search_status": outcome.status},
        )

    return search_offers


def _apply_stores(context: ShoppingContext) -> None:
    """The rule engine knows nothing about shops: exclude the other sellers here."""
    stores = context.effective_request.stores
    if not stores:
        return
    accepted: list[FilterResult] = []
    for item in [*context.accepted, *context.rejected]:
        if not sold_by(item.product.seller_name, stores):
            item.rejection_reasons.append(
                f"Seller mismatch: {item.product.seller_name or '?'} != {', '.join(stores)}"
            )
            if item.eligible:
                context.rejected.append(item)
            item.eligible = False
        elif item.eligible:
            accepted.append(item)
    context.accepted = accepted


def filtering_tool(context: ShoppingContext) -> Tool:
    @tool
    def filter_offers() -> str:
        """Remove the offers that break a mandatory criterion and record why."""
        context.accepted, context.rejected = RuleBasedAgent().filter_all(context.found, context.effective_request)
        _apply_stores(context)
        reasons: dict[str, int] = {}
        for item in context.rejected:
            for reason in item.rejection_reasons:
                kind = reason.split(":")[0]
                reasons[kind] = reasons.get(kind, 0) + 1
        return _report(
            context, "filtering_agent", status="ok" if context.accepted else "empty",
            summary=f"{len(context.accepted)} eligible, {len(context.rejected)} excluded",
            data={"eligible": len(context.accepted), "excluded": len(context.rejected), "reasons": reasons},
        )

    return filter_offers


def evaluation_tool(context: ShoppingContext) -> Tool:
    @tool
    def score_offers() -> str:
        """Score the eligible offers on the user's criteria and rank them."""
        context.ranked = evaluate(context.accepted, context.effective_request)
        if context.preferences.get("score_model") == "smart":
            context.ranked = rank_by_smart_value(
                context.ranked, context.effective_request, context.preferences, context.details_cache
            )
        best = context.ranked[0]
        return _report(
            context, "evaluation_agent", summary=f"{len(context.ranked)} offers ranked",
            data={"ranked": len(context.ranked), "best_score": best.total_score},
        )

    return score_offers


def comparison_tool(context: ShoppingContext) -> Tool:
    @tool
    def compare_offers() -> str:
        """Compare the requested products, or the three best ones when none is named."""
        products = (
            [RecommendationBuilder().describe(item) for item in context.ranked]
            if context.ranked else context.products
        )
        ranks = list(dict.fromkeys(context.ranks)) or [p["rank"] for p in products[:DEFAULT_COMPARED]]
        try:
            chosen = [context.product(rank, products) for rank in ranks][:MAX_COMPARED]
            context.comparison = compare(chosen)
        except ValueError as exc:  # includes UnknownProduct
            return _report(context, "comparison_agent", status="error", error_code="bad_rank", summary=str(exc))
        context.compared = chosen
        return _report(
            context, "comparison_agent", summary=f"{len(chosen)} products compared",
            data=context.comparison.model_dump(),
        )

    return compare_offers


def research_tool(context: ShoppingContext) -> Tool:
    @tool
    def fetch_details() -> str:
        """Fetch specs, reviews and other sellers of one product. Costs one search request."""
        try:
            product = context.product(context.ranks[0] if context.ranks else 0)
            context.details = ProductResearchAgent(context.details_cache).research(product)
        except UnknownProduct as exc:
            return _report(context, "research_agent", status="error", error_code="bad_rank", summary=str(exc))
        except SerpApiError as exc:
            return _report(
                context, "research_agent", status="error", error_code="details_unavailable", summary=str(exc)
            )
        context.details_for = product
        return _report(context, "research_agent", summary=f"Details of #{product['rank']}")

    return fetch_details


def _product_page(context: ShoppingContext, agent: str, refresh: bool = False):
    """The product in question and its page, or the error report to return."""
    try:
        product = context.product(context.ranks[0] if context.ranks else 0)
        pages = {} if refresh else context.details_cache
        page = ProductResearchAgent(pages).research(product)
    except UnknownProduct as exc:
        return None, None, _report(context, agent, status="error", error_code="bad_rank", summary=str(exc))
    except SerpApiError as exc:
        return None, None, _report(context, agent, status="error", error_code="details_unavailable", summary=str(exc))
    context.details_cache[product["offer_id"]] = page
    return product, page, None


def trust_tool(context: ShoppingContext) -> Tool:
    @tool
    def check_seller() -> str:
        """Read the seller, reviews, warranty and returns of one product. Costs one search request."""
        product, page, failure = _product_page(context, "trust_agent")
        if failure:
            return failure
        context.trust = assess_trust(product, page)
        return _report(
            context, "trust_agent", summary=f"{len(context.trust.signals)} signals, {len(context.trust.missing)} unknown",
            data={"level": context.trust.level, "signals": len(context.trust.signals), "missing": len(context.trust.missing)},
        )

    return check_seller


def price_tool(context: ShoppingContext) -> Tool:
    @tool
    def analyze_price() -> str:
        """Analyze the recorded prices of one product; checks the current price only when asked to."""
        try:
            product = context.product(context.ranks[0] if context.ranks else 0)
        except UnknownProduct as exc:
            return _report(context, "price_agent", status="error", error_code="bad_rank", summary=str(exc))
        gone = False
        if context.refresh_price:
            product, page, failure = _product_page(context, "price_agent", refresh=True)
            if failure:
                return failure
            store = find_store(product, page)
            gone = store is None
            if store:
                now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                context.price_history.append({"date": now, "price": store["price"], "seller": product.get("seller_name")})
        context.prices = analyze_prices(product["offer_id"], context.price_history, context.price_target)
        context.prices.seller, context.prices.seller_gone = product.get("seller_name"), gone
        return _report(
            context, "price_agent", status="ok" if context.price_history else "empty",
            summary=f"{context.prices.observations} observations", data={"observations": context.prices.observations},
        )

    return analyze_price


def build_result(context: ShoppingContext) -> None:
    """Assemble the displayable result of a new search, with the notable products marked."""
    result = RecommendationBuilder().explain(context.ranked, context.rejected)
    products = result["recommendations"]
    notable = highlights(products)
    for product in products:
        if product["rank"] == notable.best_value and not product["positioning"]:
            product["positioning"] = "Best value for money"
    result["highlights"] = notable.model_dump()
    result["request"] = context.request.model_dump(exclude_unset=True)
    result["data_source"] = "google_shopping" if context.found else "none"
    result["search_status"] = context.search_status
    result["search_notice"] = context.search_notice
    if not products:
        result["message"] = (
            context.search_notice
            or "No products match your requirements. Consider adjusting your budget or constraints."
        )
    if context.remarks:
        result["remarks"] = [remark.model_dump() for remark in context.remarks]
    context.result = result


def recommendation_tool(context: ShoppingContext) -> Tool:
    @tool
    def build_recommendations() -> str:
        """Turn the ranking into explained recommendations and mark the notable products."""
        build_result(context)
        products = context.result["recommendations"]
        return _report(
            context, "recommendation_agent", status="ok" if products else "empty",
            summary=f"{len(products)} recommendations", data=context.result["highlights"],
        )

    return build_recommendations
