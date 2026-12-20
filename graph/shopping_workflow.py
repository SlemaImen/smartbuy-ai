"""LangGraph-style workflow orchestrating the full shopping pipeline.

Steps:
  1. Analyze request  — parse natural language into structured criteria
  2. Search products   — fetch real products via SerpApi Google Shopping
  3. Normalize          — clean and deduplicate raw data
  4. Filter (Rule-Based Agent) — hard constraint eligibility check
  5. Goal scoring (Goal-Based Agent) — penalty-based goal evaluation
  6. Rank (Utility-Based Agent) — multi-criteria utility scoring
  7. Recommend          — generate human-readable explanations
"""

import logging
from typing import Any, TypedDict

from models.customer_request import CustomerRequest
from models.product import Product, NormalizedProduct, FilterResult, ScoredProduct
from agents.request_analyzer import RequestAnalyzer
from agents.rule_based_agent import RuleBasedAgent
from agents.goal_based_agent import GoalBasedAgent
from agents.utility_agent import UtilityAgent
from agents.recommendation_agent import RecommendationAgent
from tools.product_normalizer import ProductNormalizer
from tools.serpapi_google_shopping import search_google_shopping

logger = logging.getLogger(__name__)


class ShoppingState(TypedDict, total=False):
    raw_query: str
    request: CustomerRequest
    raw_products: list[Product]
    data_source: str
    search_status: str
    search_notice: str | None
    normalized_products: list[NormalizedProduct]
    accepted: list[FilterResult]
    rejected: list[FilterResult]
    ranked: list[ScoredProduct]
    result: dict[str, Any]
    error: str | None


def step_analyze_request(state: ShoppingState) -> ShoppingState:
    analyzer = RequestAnalyzer()
    request = analyzer.analyze(state["raw_query"])
    state["request"] = request
    return state


def step_search_products(state: ShoppingState) -> ShoppingState:
    request = state["request"]
    country = request.hard_constraints.delivery_country or "BE"
    search = search_google_shopping(
        request.raw_query,
        request.category,
        country=country,
    )

    state["raw_products"] = search.products
    state["data_source"] = "google_shopping" if search.products else "none"
    state["search_status"] = search.status
    state["search_notice"] = search.message
    logger.info(
        "Internet search completed: status=%s products=%d country=%s",
        search.status,
        len(search.products),
        country,
    )
    return state


def step_normalize(state: ShoppingState) -> ShoppingState:
    normalizer = ProductNormalizer()
    state["normalized_products"] = normalizer.normalize_all(state["raw_products"])
    return state


def step_filter(state: ShoppingState) -> ShoppingState:
    agent = RuleBasedAgent()
    accepted, rejected = agent.filter_all(
        state["normalized_products"], state["request"]
    )
    state["accepted"] = accepted
    state["rejected"] = rejected
    logger.info(
        "Rule-Based Agent: eligible=%d rejected=%d",
        len(accepted),
        len(rejected),
    )
    return state


def step_goal_score(state: ShoppingState) -> ShoppingState:
    """Goal-Based Agent: compute penalty scores for each eligible product."""
    agent = GoalBasedAgent()
    products = [r.product for r in state["accepted"]]
    goal_scores = agent.evaluate_all(products, state["request"])
    state["_goal_scores"] = goal_scores
    logger.info(
        "Goal-Based Agent: scored %d products (avg goal=%.1f)",
        len(goal_scores),
        sum(g.goal_score for g in goal_scores) / len(goal_scores) if goal_scores else 0,
    )
    return state


def step_rank(state: ShoppingState) -> ShoppingState:
    agent = UtilityAgent()
    ranked = agent.rank(state["accepted"], state["request"])
    goal_scores = state.get("_goal_scores", [])
    product_goals = {
        r.product.offer_id: g
        for r, g in zip(state["accepted"], goal_scores)
    }
    for item in ranked:
        goal = product_goals.get(item.product.offer_id)
        if goal:
            item.goal = goal
    state["ranked"] = ranked
    logger.info("Utility-Based Agent: ranked %d products.", len(ranked))
    return state


def step_recommend(state: ShoppingState) -> ShoppingState:
    agent = RecommendationAgent()
    state["result"] = agent.explain(
        state["ranked"],
        state["rejected"],
        raw_query=state["raw_query"],
    )
    return state


def run_pipeline(raw_query: str) -> dict[str, Any]:
    """Execute the full pipeline sequentially."""
    logger.info("Search prompt: %r", raw_query)
    state: ShoppingState = {"raw_query": raw_query}

    state = step_analyze_request(state)
    state = step_search_products(state)
    state = step_normalize(state)
    state = step_filter(state)

    if not state["accepted"]:
        result = {
            "recommendations": [],
            "rejected": [
                {"name": r.product.name, "reasons": r.rejection_reasons}
                for r in state["rejected"]
            ],
            "total_found": len(state["rejected"]),
            "total_eligible": 0,
            "message": (
                state.get("search_notice")
                or "No products match your requirements. Consider adjusting your budget or constraints."
            ),
        }
        result["data_source"] = state["data_source"]
        result["search_status"] = state["search_status"]
        result["search_notice"] = state.get("search_notice")
        return result

    state = step_goal_score(state)
    state = step_rank(state)
    state = step_recommend(state)
    result = state["result"]
    result["data_source"] = state["data_source"]
    result["search_status"] = state["search_status"]
    result["search_notice"] = state.get("search_notice")
    return result
