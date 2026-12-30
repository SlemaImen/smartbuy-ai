"""The workflow of one conversation turn, as a LangGraph graph.

LangGraph decides what runs next: branches, parallel searches, loops, pauses and saved progress.
Each node hands its work to a SmolAgents agent, or to a small service.

    plan ─┬─ ask_user ⏸ ─ plan
          └─ remember ─ [agents of the plan] ─ finish

    prepare_search ─ search × 1..3 (parallel) ─ merge_searches ─┬─ broaden ─ search (once)
                                                                ├─ search_failed ⏸
    filtering_agent ─ relax ⏸ ─ filtering_agent                 └─ next agent
"""

from langgraph.graph import END, START, StateGraph

from qavyn.ai.orchestration.nodes import (
    FACTORIES,
    _agent_node,
    _memory_nodes,
    _price_node,
    _purchase_nodes,
    ask_user,
    broaden_search,
    merge_searches,
    plan_turn,
    prepare_search,
    relax_criterion,
    search,
    search_failed,
)
from qavyn.ai.orchestration.routing import after_checkout, after_filtering, after_search, fan_out, next_agent
from qavyn.ai.orchestration.state import WorkflowState, new_state
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore

__all__ = ["FACTORIES", "WorkflowState", "build_graph", "new_state"]


def build_graph(store: MemoryStore | None = None, checkpointer=None):
    remember, finish = _memory_nodes(store)
    graph = StateGraph(WorkflowState)
    prepare_purchase, authorize, follow_orders = _purchase_nodes(store)
    special = {"price_agent": _price_node(store), "checkout_agent": prepare_purchase, "order_agent": follow_orders}
    simple_agents = [name for name in FACTORIES if name != "search_agent"]
    destinations = ["prepare_search", *simple_agents, "finish"]

    graph.add_node("plan", plan_turn, destinations=("ask_user", "remember"))
    graph.add_node("ask_user", ask_user, destinations=("plan",))
    graph.add_node("remember", remember)
    for name in simple_agents:
        graph.add_node(name, special.get(name) or _agent_node(name))
    graph.add_node("authorize_purchase", authorize)
    graph.add_node("prepare_search", prepare_search)
    graph.add_node("search_agent", search)
    graph.add_node("merge_searches", merge_searches)
    graph.add_node("broaden", broaden_search)
    graph.add_node("search_failed", search_failed, destinations=("prepare_search", "plan"))
    graph.add_node("relax", relax_criterion, destinations=tuple([*destinations, "plan"]))
    graph.add_node("finish", finish)

    graph.add_edge(START, "plan")
    graph.add_conditional_edges("remember", next_agent, destinations)
    for name in simple_agents:
        if name == "filtering_agent":
            graph.add_conditional_edges(name, after_filtering, ["relax", *destinations])
        elif name == "checkout_agent":
            graph.add_conditional_edges(name, after_checkout, ["authorize_purchase", "finish"])
        else:
            graph.add_conditional_edges(name, next_agent, destinations)
    graph.add_conditional_edges("authorize_purchase", next_agent, destinations)
    graph.add_conditional_edges("prepare_search", fan_out, ["search_agent"])
    graph.add_edge("search_agent", "merge_searches")
    graph.add_conditional_edges("merge_searches", after_search, ["broaden", "search_failed", *destinations])
    graph.add_conditional_edges("broaden", fan_out, ["search_agent"])
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
