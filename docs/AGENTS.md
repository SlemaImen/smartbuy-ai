# QAVYN: agents

Other documents: [architecture](ARCHITECTURE.md), [data flow](DATA_FLOW.md), [security](SECURITY.md).

All paths below are relative to `src/qavyn/`.

## 1. The agents

| Agent | Responsibility | Type | File |
|---|---|---|---|
| Preference (personal shopper) | Message to criteria | Hybrid | `ai/agents/preference_agent.py` |
| Search (discovery) | Live offers, normalized, without duplicates | Rules | `ai/agents/search_agent.py` |
| Filtering | Mandatory criteria, reason of each exclusion | Rules | `ai/agents/filtering_agent.py` |
| Evaluation | Goal penalties, utility, Smart Value | Rules | `ai/agents/evaluation_agent.py` |
| Comparison | Differences, strengths, price gap | Rules | `ai/agents/comparison_agent.py` |
| Research | Specs, reviews, other sellers | Rules | `ai/agents/research_agent.py` |
| Trust | Seller and reviews: known, assessed, missing | Rules | `ai/agents/trust_agent.py` |
| Price | Recorded prices, targets | Rules | `ai/agents/price_agent.py` |
| Recommendation (explainability) | Final ranking and written advice | Hybrid | `ai/agents/recommendation_agent.py` |
| Checkout | Verifies and prepares a purchase | Rules | `ai/agents/checkout_agent.py` |
| Orders | References, status, tracking | Rules | `ai/agents/order_agent.py` |

The planner in `ai/orchestration/planning.py` is not one of the eleven: it is an `LLMAgent` that returns an `OrchestrationPlan`, replaced by keywords when no model is available.

## 2. SmolAgents implementation

`ai/agents/base.py` defines three kinds of `ToolCallingAgent`:

- `RuleAgent` uses `PolicyModel`, a SmolAgents `Model` whose next call is chosen by Python. It costs nothing and cannot be redirected by text.
- `LLMAgent` calls the configured model and must return a Pydantic contract.
- `HybridAgent` tries the model, then falls back on rules.

`CodeAgent` is not used: it would run model-written code after reading third-party text.

Every agent is built the same way, in three files: a factory in `ai/agents/x_agent.py` that gives the agent its tool, name, description and prompt; its tool in `ai/tools/x_tool.py`; and its prompt `X_PROMPT` in `ai/prompts/prompts.py` (role, tool, output). The prompt of a `RuleAgent` documents it: no model reads it.

The logic a tool calls is plain Python without any agent framework, in `application/` (for example `application/use_cases/search_products.py`) or in `domain/` (the engines and services). `ai/tools/reporting.py` holds what the tools share: the report they return and the page of one product.

The language model clients are in `infrastructure/external/llm/llm_client.py`.

### Registration and call

`ai/orchestration/nodes.py` maps each agent name to its factory in `FACTORIES` and to a one-line task in `TASKS`. Agents are not kept alive: a graph node builds a fresh one for the current context, calls it with `run_agent()`, and reads its report. The Checkout and Order agents receive one extra argument, the manager from `application/use_cases/` that their tool calls.

The [README](../README.md#how-the-agents-are-created) walks through the Search Agent file by file.

## 3. Add an agent

1. Write the logic in `application/` or `domain/` and a tool factory in its own file, `ai/tools/my_tool.py`.
2. Write `MY_PROMPT` in `ai/prompts/prompts.py`: the role of the agent, its tool, what it returns.
3. Create `ai/agents/my_agent.py` with a `create_my_agent(context)` factory that gives the agent its tool, name, description and prompt.
4. Add its name to `AgentName` in `application/dto/agent_result.py`, to `ORDER` in `ai/orchestration/planning.py`, to `FACTORIES` and `TASKS` in `ai/orchestration/nodes.py` and to `STEPS` in `application/workflows/shopping_workflow.py`, add its `doing_` and `did_` texts in `config/translations.py`, and describe it in `ORCHESTRATOR_PROMPT`.
