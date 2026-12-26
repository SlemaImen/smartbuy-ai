# Shopilot: technical documentation

## 1. Vision

Shopilot is a shopping co-pilot: **Discover. Compare. Decide. Purchase.** It understands a need, searches live offers, explains a ranking and prepares the purchase. The person keeps the decision and the payment.

Three rules shape the design:

1. **Models talk, Python computes.** Prices, scores, limits and purchases never depend on model-written text.
2. **Nothing is overstated.** Missing data is shown as missing; an order is "confirmed" only when a reliable source says so.
3. **Buying needs a person.** No agent has a tool that authorizes or executes a purchase.

## 2. Architecture

```mermaid
flowchart LR
    UI[ui/<br>Streamlit pages] --> O[orchestration/<br>LangGraph workflow]
    O --> A[agents/<br>SmolAgents]
    A --> T[tools/<br>agent tools, storage]
    T --> S[services/<br>search, scoring, analysis]
    T --> C[checkout/<br>prepare, execute, orders]
    UI -->|explicit authorization| C
    C --> P[security/<br>policy, limits, audit]
    C --> M[merchant_adapters/<br>sandbox, shopify, redirect]
    M --> I[integrations/<br>Shopify client]
```

| Folder | Role | May call a language model |
|---|---|---|
| `ui/` | Display and input | No |
| `orchestration/` | Order of the steps, pauses, saved progress | Planner only |
| `agents/` | One specialist per file | Preference and Recommendation |
| `services/` | Search, filtering, scoring, trust, prices, cart totals, statistics | Optional criteria extraction and advice |
| `checkout/`, `security/`, `integrations/` | Purchases | **Never** |
| `models/` | Pydantic contracts | No |

## 3. Agents

| Agent | Responsibility | Type |
|---|---|---|
| Preference (personal shopper) | Message to criteria | Hybrid |
| Search (discovery) | Live offers, normalized, without duplicates | Rules |
| Filtering | Mandatory criteria, reason of each exclusion | Rules |
| Evaluation | Goal penalties, utility, Smart Value | Rules |
| Comparison | Differences, strengths, price gap | Rules |
| Research | Specs, reviews, other sellers | Rules |
| Trust | Seller and reviews: known, assessed, missing | Rules |
| Price | Recorded prices, targets | Rules |
| Recommendation (explainability) | Final ranking and written advice | Hybrid |
| Checkout | Verifies and prepares a purchase | Rules |
| Orders | References, status, tracking | Rules |

### SmolAgents implementation

`agents/base.py` defines three kinds of `ToolCallingAgent`:

- `RuleAgent` uses `PolicyModel`, a SmolAgents `Model` whose next call is chosen by Python. It costs nothing and cannot be redirected by text.
- `LLMAgent` calls the configured model and must return a Pydantic contract.
- `HybridAgent` tries the model, then falls back on rules.

`CodeAgent` is not used: it would run model-written code after reading third-party text.

## 4. Workflow

LangGraph runs the conversation graph described in the [README](../README.md#architecture). A purchase uses the same graph in its own thread (`purchase-...`):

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
- Only `ui/views/8_Panier.py` records an authorization. A resumed workflow carries its identifier, which the policy checks in the database; a text such as "yes" is refused.
- The planner cannot choose the Checkout agent: it is removed from every plan, whether written by a model or by keywords.
- In the conversation, "buy number 1" adds the product to the cart. Nothing more.

## 5. Recommendation algorithms

1. **Rules** (`services/rule_based_agent.py`): mandatory criteria exclude an offer.
2. **Goals** (`services/goal_based_agent.py`): distance to the wishes becomes a penalty.
3. **Utility** (`services/utility_agent.py`): weighted score out of 100. This is the default ranking.
4. **Smart Value** (`services/smart_value.py`), optional: requirement match 35 %, quality 20 %, total price 20 %, seller trust 15 %, reviews 10 %.

A criterion that no offer documents is ignored; when only some lack it, they get a neutral 50. The purchase features do not change these engines.

## 6. Checkout

`CheckoutManager` has three steps:

| Step | What happens |
|---|---|
| `prepare` | Reads price and stock again when the merchant allows it, computes the total, applies the policy. Valid 15 minutes. |
| `authorize` | Compares the fingerprint of what was on screen with the saved checkout, records an authorization valid 5 minutes, usable once. |
| `execute` | Checks everything again, writes the order, then calls the merchant. Calling it again returns the same order. |

The fingerprint covers products, quantities, prices, shipping, currency, country and postal code. Any change requires a new authorization.

### Merchant integrations

| Adapter | When | What it does | Highest status it can give |
|---|---|---|---|
| `SandboxAdapter` | Default choice | Simulated payment: approved, declined or error. No network. | Confirmed, always marked SANDBOX |
| `ShopifyAdapter` | Products of the configured store | Creates a Shopify cart; the person pays on Shopify's hosted page | Confirmed, only when the Admin API says the order is paid |
| `RedirectAdapter` | Every other seller | Link to the seller's page | "Redirected, not verified", or "bought, as you said" |

A product found through Google Shopping belongs to an unknown merchant system, so it is always redirected.

**Shopify limits.** The search, price check and cart were tried against Shopify's public mock store. The order status (Admin API) was tested with simulated answers only, never with a real store. Try it first with a development store and Shopify's test payments: these orders are labelled TEST ORDER and are left out of the spending. Without `SHOPIFY_ADMIN_TOKEN`, an order stays "awaiting payment" until the person declares it. Shipping and taxes are added on Shopify's page: the amount paid can exceed the amount checked against the limits, and both are then shown.

**Add a merchant.** Subclass `MerchantAdapter` (`supports`, `verify`, `execute`, optionally `can_refresh` and `refresh`), add it to `default_adapters()` before `RedirectAdapter`, and add its mode to `Mode` with its `mode_` and `authorize_` texts. Set `confirmed` only from a reliable answer of the merchant.

### Order statuses

`processing`, `confirmed`, `awaiting_payment`, `redirected`, `declared`, `failed`, `cancelled`, `refunded`, `unknown`. An order interrupted while being sent becomes `unknown` and is never sent again automatically.

## 7. Security and authorization

| Risk | Protection |
|---|---|
| Purchase without consent | Checkbox and button showing the exact amount; authorization stored, single use |
| Order changed after consent | Fingerprint compared at authorization and at execution |
| Overspending | Limits per purchase (500 EUR) and per month (1000 EUR) by default, set in Preferences, checked twice |
| Duplicate order | One order per checkout (database constraint); same content blocked for 30 minutes |
| Prompt injection | Agents have no purchase tool; merchant text is treated as data |
| Card theft | No card field anywhere; payment on the merchant's page; only HTTPS links without embedded login |
| Leaked credentials | Tokens stay in `.env` and in headers, are never logged, and never follow an HTTP redirect |
| Disputes | Audit log of each step, limited to an allow-list of fields |

Redirected and unpaid orders count against the monthly limit until the person says they did not buy.

**Known limits.** The database is a local file without encryption, and the audit log can be erased from Preferences. The app has one profile and no login: do not host it for several people without the demo mode. The postal code is saved locally; it is not sent to sellers.

## 8. Installation and environment variables

See the [README](../README.md#quick-start) for the installation.

| Variable | Needed | Use |
|---|---|---|
| `SERPAPI_API_KEY` | Yes | Google Shopping search |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | No | Claude |
| `OPENAI_API_KEY`, `OPENAI_API_BASE`, `MODEL_ID` | No | OpenAI or a compatible API |
| `LLM_PROVIDER` | No | Which one to use when both are set |
| `SHOPIFY_STORE_DOMAIN` | No | Your store, e.g. `my-shop.myshopify.com` |
| `SHOPIFY_STOREFRONT_TOKEN` | No | Storefront access, if the store requires a token |
| `SHOPIFY_ADMIN_TOKEN` | No | Order status, scope `read_orders` only |
| `SHOPILOT_DB` | No | Database file. `SMARTBUY_DB` still works; the default stays `data/smartbuy.db` |
| `SHOPILOT_DEMO` | No | `1` for a [public demo](../README.md#public-demo) |
| `SHOPILOT_DEMO_VISITOR_LIMIT`, `SHOPILOT_DEMO_DAILY_LIMIT` | No | Paid requests per visit (5) and per day (20) |
| `SHOPILOT_DEMO_DIR` | No | Folder of the visitors' temporary files |

Only offers in EUR are used.

## 9. Tests

```bash
pytest tests/ -v
```

The tests use no network, no key and a temporary database.

| File | Covers |
|---|---|
| `test_purchase.py` | Cart, limits, authorization, expiry, duplicates, adapters, orders, audit, purchase workflow |
| `test_purchase_pages.py` | Cart, orders, statistics and dashboard screens |
| `test_demo.py` | Separate visitors, search limits, Sandbox only |
| `test_agents.py`, `test_orchestrator.py`, `test_workflow_graph.py` | Agents, delegation, pauses, resuming |
| `test_scoring.py`, `test_rules.py`, `test_goal_agent.py`, `test_insights.py` | Recommendation engines, Smart Value, trust, prices |
| `test_ui_pages.py` | Every page in the four languages |

### Try a purchase without paying

1. Add a product to the cart and open **Cart**.
2. Keep **Sandbox**, enter a postal code and choose the simulated answer: approved, declined or error.
3. Check the summary, tick the box and authorize.
4. Open **My orders**: the order is marked SANDBOX and does not count as spending.
