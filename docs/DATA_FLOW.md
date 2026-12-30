# QAVYN: data flow

Other documents: [architecture](ARCHITECTURE.md), [agents](AGENTS.md), [security](SECURITY.md).

All paths below are relative to `src/qavyn/`.

## 1. How a request travels through the layers

A message typed on the Assistant page:

| Step | Layer | File |
|---|---|---|
| 1. The page reads the message | presentation | `presentation/streamlit/views/assistant.py` |
| 2. The conversation keeps its state and hands the message to the orchestrator | application | `application/services/shopping_service.py` |
| 3. The orchestrator starts or resumes the graph and saves progress | ai | `ai/orchestration/orchestrator.py`, `checkpoints.py` |
| 4. The graph plans the turn and calls the agents in order | ai | `ai/orchestration/planning.py`, `graph.py`, `nodes.py`, `routing.py`, `state.py` |
| 5. Each agent calls its single tool | ai | `ai/agents/`, `ai/tools/` |
| 6. The tool calls plain Python | application, domain | `application/use_cases/`, `domain/engines/`, `domain/services/` |
| 7. That code reaches the outside world | infrastructure | `infrastructure/external/serpapi/`, `infrastructure/external/shopify/`, `infrastructure/persistence/` |
| 8. The orchestrator builds a `ShoppingResponse`, which the page displays | ai, presentation | `application/dto/agent_result.py`, `presentation/streamlit/components/` |

The Explore Products page and the command line (`main.py`) skip the conversation: they call `run_pipeline()` in `application/workflows/shopping_workflow.py`, which runs the same graph without questions or validation.

Data and control are separate:

- **Data** goes through `ShoppingContext` (`application/dto/shopping_context.py`). Prices, scores and links never pass through a model, so it cannot alter them.
- **Control** goes through the graph: each node calls one agent, which returns an `AgentReport` (status, summary, error code). The context is plain JSON between two nodes, so it can be saved.

## 2. Workflow

LangGraph runs the conversation graph described in the [README](../README.md#architecture). The graph is assembled in `ai/orchestration/graph.py` from the steps in `nodes.py` and the decisions in `routing.py`; `state.py` defines what a turn carries from step to step and `checkpoints.py` saves progress after each step.

A purchase uses the same graph in its own thread (`purchase-...`):

```mermaid
flowchart TD
    C([Cart page]) --> K[Checkout Agent: verify]
    K -->|a check blocks| B([Blocked, with the reason])
    K --> W[/authorize_purchase: waits/]
    W -->|authorization recorded by the page| E[CheckoutManager.execute]
    W -->|given up or expired| X([Forgotten])
    E --> OA[Order Agent] --> Z([Order])
```

- The pause survives a restart.
- Only `presentation/streamlit/views/cart.py` records an authorization, through `application/workflows/purchase_workflow.py`. A resumed workflow carries its identifier, which the policy checks in the database; a text such as "yes" is refused.
- The planner cannot choose the Checkout agent: it is removed from every plan, whether written by a model or by keywords.
- In the conversation, "buy number 1" adds the product to the cart. Nothing more.

## 3. Recommendation algorithms

1. **Rules** (`domain/engines/eligibility_engine.py`): mandatory criteria exclude an offer.
2. **Goals** (`domain/engines/goal_engine.py`): distance to the wishes becomes a penalty.
3. **Utility** (`domain/engines/utility_engine.py`): weighted score out of 100. This is the default ranking.
4. **Smart Value** (`domain/engines/smart_value.py`), optional: requirement match, quality, total price, seller trust and reviews.

`domain/engines/ranking_engine.py` combines the goal and utility engines. The default weights are in `config/ranking.py`.

This repository holds a demo version of the goal, utility and Smart Value engines and of the default weights; the full version is in the private `qavyn_core` package (see `config/core.py`). A criterion that no offer documents is ignored. The purchase features do not change these engines.

## 4. Checkout

`CheckoutManager` (`application/use_cases/purchase_products.py`) has three steps:

| Step | What happens |
|---|---|
| `prepare` | Reads price and stock again when the merchant allows it, computes the total, applies the policy. Valid 15 minutes. |
| `authorize` | Compares the fingerprint of what was on screen with the saved checkout, records an authorization valid 5 minutes, usable once. |
| `execute` | Checks everything again, writes the order, then calls the merchant. Calling it again returns the same order. |

The fingerprint covers products, quantities, prices, shipping, currency, country and postal code. Any change requires a new authorization.

The rules applied at `prepare` and `execute` are in `domain/policies/purchase_policy.py` and `security/spending_limits.py`; the authorization is recorded by `security/authorization.py`. See [SECURITY.md](SECURITY.md).

### Merchant integrations

The adapters are in `infrastructure/external/merchants/`; the Shopify client they use is `infrastructure/external/shopify/shopify_client.py`.

| Adapter | When | What it does | Highest status it can give |
|---|---|---|---|
| `SandboxAdapter` | Default choice | Simulated payment: approved, declined or error. No network. | Confirmed, always marked SANDBOX |
| `ShopifyAdapter` | Products of the configured store | Creates a Shopify cart; the person pays on Shopify's hosted page | Confirmed, only when the Admin API says the order is paid |
| `RedirectAdapter` | Every other seller | Link to the seller's page | "Redirected, not verified", or "bought, as you said" |

A product found through Google Shopping belongs to an unknown merchant system, so it is always redirected.

**Shopify limits.** The search, price check and cart were tried against Shopify's public mock store. The order status (Admin API) was tested with simulated answers only, never with a real store. Try it first with a development store and Shopify's test payments: these orders are labelled TEST ORDER and are left out of the spending. Without `SHOPIFY_ADMIN_TOKEN`, an order stays "awaiting payment" until the person declares it. Shipping and taxes are added on Shopify's page: the amount paid can exceed the amount checked against the limits, and both are then shown.

**Add a merchant.** Subclass `MerchantAdapter` from `infrastructure/external/merchants/base_adapter.py` (`supports`, `verify`, `execute`, optionally `can_refresh` and `refresh`), add it to `default_adapters()` in `application/use_cases/purchase_products.py` before `RedirectAdapter`, and add its mode to `Mode` in `domain/entities/order.py` with its `mode_` and `authorize_` texts in `config/translations.py`. Set `confirmed` only from a reliable answer of the merchant.

### Order statuses

`processing`, `confirmed`, `awaiting_payment`, `redirected`, `declared`, `failed`, `cancelled`, `refunded`, `unknown`. An order interrupted while being sent becomes `unknown` and is never sent again automatically.

`OrderManager` (`application/use_cases/manage_orders.py`) follows the orders: news from the merchant when it can be asked, else what the person says.
