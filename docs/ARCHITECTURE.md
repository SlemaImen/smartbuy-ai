# QAVYN: architecture

Other documents: [agents](AGENTS.md), [data flow](DATA_FLOW.md), [security](SECURITY.md), [decision records](ADR/0001-layered-architecture.md).

## 1. Vision

QAVYN is a shopping intelligence agent. It doesn't simply ask "Where can I buy this cheaper?" but answers **"Which product is actually worth my money?"** It understands a need, searches live offers, explains a ranking and prepares the purchase. The person keeps the decision and the payment.

Three rules shape the design:

1. **Models talk, Python computes.** Prices, scores, limits and purchases never depend on model-written text.
2. **Nothing is overstated.** Missing data is shown as missing; an order is "confirmed" only when a reliable source says so.
3. **Buying needs a person.** No agent has a tool that authorizes or executes a purchase.

## 2. Layers

The code is one Python package, `qavyn`, in `src/qavyn/`. Imports have the form `from qavyn.<layer>...`.

```mermaid
flowchart LR
    UI[presentation/streamlit<br>pages] --> W[application/<br>workflows, services, use cases]
    W --> O[ai/orchestration<br>LangGraph workflow]
    O --> A[ai/agents<br>SmolAgents]
    A --> T[ai/tools<br>agent tools]
    T --> S[application/use_cases<br>domain/engines, domain/services]
    T --> C[application/use_cases<br>prepare, execute, orders]
    UI -->|explicit authorization| C
    C --> P[domain/policies, security/<br>policy, limits, audit]
    C --> M[infrastructure/external/merchants<br>sandbox, shopify, redirect]
    M --> I[infrastructure/external/shopify<br>Shopify client]
    S --> X[infrastructure/external/serpapi<br>infrastructure/persistence]
```

| Layer | Holds | May call a language model |
|---|---|---|
| `presentation/streamlit/` | Display and input: `app.py`, `layout.py`, `navigation.py`, `components/`, `views/`, `assets/` | No |
| `application/workflows/` | Entry points of the pages and of the command line: `shopping_workflow.py`, `purchase_workflow.py` | No |
| `application/services/` | Conversation state, keyword extraction, follow-ups, saved preferences, search strategy, relaxation, statistics, text templates and the check of model-written text | No: the model calls are made by the agents |
| `application/use_cases/` | Search, product research, displayable results, cart totals, purchases (`CheckoutManager`), orders (`OrderManager`) | No |
| `application/dto/` | Pydantic contracts between the orchestrator, the agents and the interface (`agent_result.py`), and the workspace of one request (`shopping_context.py`) | No |
| `domain/entities/`, `domain/value_objects/` | Product, cart, checkout, authorization, order; structured criteria | No |
| `domain/engines/` | Eligibility, goal, utility, ranking and Smart Value engines | No |
| `domain/services/` | Normalization, comparison, trust, prices | No |
| `domain/policies/` | What a purchase must respect | **Never** |
| `ai/orchestration/` | Order of the steps, pauses, saved progress: `graph.py`, `state.py`, `nodes.py`, `routing.py`, `checkpoints.py`, `orchestrator.py`, `planning.py` | Planner only |
| `ai/agents/` | One specialist per file | Preference and Recommendation |
| `ai/tools/`, `ai/prompts/` | One tool per agent; the prompts | No |
| `infrastructure/external/` | `serpapi/` (Google Shopping), `shopify/` (Storefront and Admin APIs), `llm/` (Claude and OpenAI-compatible clients), `merchants/` (sandbox, shopify, redirect adapters, simulated payment) | Only `llm/`, which is the model client; `merchants/` and `shopify/` **never** |
| `infrastructure/persistence/` | `sqlite/database.py` and the two stores in `repositories/` | No |
| `infrastructure/demo.py` | Public demo: separate visitors, limited searches | No |
| `security/` | Purchase authorization, spending limits, audit log | **Never** |
| `config/` | Settings, ranking weights, brands, shops, translations, logging | No |

`src/qavyn/main.py` is the command-line entry point.

### Planned, not built

These packages exist only as an `__init__.py` with a docstring. They contain no code and no feature depends on them.

| Package | Intended for | Today |
|---|---|---|
| `presentation/api/` (`routes/`, `schemas/`) | HTTP API | The app is only reachable through Streamlit and the command line |
| `domain/repositories/` | Storage interfaces the domain depends on | The stores in `infrastructure/persistence/` are used directly |
| `ai/memory/` | Conversation memory of the agents | Preferences and history live in `infrastructure/persistence/` |
| `ai/guardrails/` | Checks on what goes into and comes out of the model | The rules are in `ai/prompts/` and `application/services/advice.py` |
| `infrastructure/persistence/postgres/` | PostgreSQL storage | The app runs on SQLite |
| `infrastructure/cache/` | Shared cache | Nothing |
| `infrastructure/messaging/` | Queues and events | Nothing |
| `infrastructure/monitoring/` | Metrics and tracing | Nothing |
| `tests/contract/` | Contract tests of SerpApi and Shopify | Nothing |

`migrations/` at the root is empty. `scripts/accounts.py` names the first administrator, gives recovery codes and imports older data.

### Dependency direction

The intended direction is:

```
presentation -> application -> domain
```

- `domain` should import nothing from the other layers.
- `ai` and `infrastructure` plug in: `ai` drives the application and the domain through its tools, `infrastructure` provides the outside world (SerpApi, Shopify, language models, SQLite).
- `security` and `config` are used by several layers.

This is the intention, not yet the state of the code. The files were moved into the layers without being rewritten, and some imports still point the wrong way: three domain services import their result types from `application/dto/`, the purchase policy imports from `security/`, the application layer starts the orchestrator in `ai/` and imports the stores and adapters of `infrastructure/` directly, and several pages do the same. The exact list is in [ADR 0001](ADR/0001-layered-architecture.md).

### Pages

Page files are in `src/qavyn/presentation/streamlit/views/`: `assistant.py`, `discover.py`, `comparison.py`, `recommendations.py`, `promotions.py`, `preferences.py`, `price_watch.py`, `trust.py`, `dashboard.py`, `cart.py`, `orders.py`, `insights.py`. The folder is named `views`, not `pages`, on purpose: Streamlit bypasses the router on direct links when a `pages` folder sits next to the app. `navigation.py` declares the pages and the menu. The CSS files, the logos and the robot are in `assets/`. The account pages are `landing.py`, `login.py`, `register.py`, `verify.py`, `recover.py`, `profile.py` and `admin.py`; `history.py` lists past searches and saved comparisons.

The main picture of the robot is `assets/robot.webp` (transparent background, 812 x 786); the original is in `docs/brand/`. The other poses are drawings: each file of `assets/poses/` adds arms and objects to the shared `body.svg`, and `components/mascot.py` assembles them. `robot-face.svg` is the small head used in the chat.

## 3. Installation and environment variables

```bash
pip install -r requirements.txt
pip install -e .

# Streamlit UI
streamlit run src/qavyn/presentation/streamlit/server.py

# Command line
qavyn "laptop, 16 GB RAM, budget 1000 euros"
python -m qavyn.main "laptop, 16 GB RAM, budget 1000 euros"
```

`pip install -e .` installs the `qavyn` package from `src/` and the `qavyn` command, both declared in `pyproject.toml`. See the [README](../README.md#quick-start) for the virtual environment and the keys.

On Streamlit Community Cloud the main file path is `src/qavyn/presentation/streamlit/app.py`. A deployment made before the move to `src/qavyn/` must be changed to this path.

| Variable | Needed | Use |
|---|---|---|
| `SERPAPI_API_KEY` | Yes | Google Shopping search |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | No | Claude |
| `OPENAI_API_KEY`, `OPENAI_API_BASE`, `MODEL_ID` | No | OpenAI or a compatible API |
| `LLM_PROVIDER` | No | Which one to use when both are set |
| `SHOPIFY_STORE_DOMAIN` | No | Your store, e.g. `my-shop.myshopify.com` |
| `SHOPIFY_STOREFRONT_TOKEN` | No | Storefront access, if the store requires a token |
| `SHOPIFY_ADMIN_TOKEN` | No | Order status, scope `read_orders` only |
| `QAVYN_DB` | No | Database file. `SMARTBUY_DB` still works; the default stays `data/smartbuy.db` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | No | Account emails. `accounts.db` and `users/` sit next to the database file |
| `QAVYN_DEMO` | No | `1` for a [public demo](../README.md#public-demo) |
| `QAVYN_DEMO_VISITOR_LIMIT`, `QAVYN_DEMO_DAILY_LIMIT` | No | Paid requests per visit (5) and per day (20) |
| `QAVYN_DEMO_DIR` | No | Folder of the visitors' temporary files |

Only offers in EUR are used.

## 4. Tests

```bash
pytest
```

`pyproject.toml` points pytest at `tests/` and puts `src/` on the path. The tests use no network, no key and a temporary database. To try a purchase by hand, see [SECURITY.md](SECURITY.md#3-try-a-purchase-without-paying).

| Folder | File | Covers |
|---|---|---|
| `tests/unit/` | `test_scoring.py`, `test_rules.py`, `test_goal_agent.py` | Recommendation engines |
| `tests/unit/` | `test_normalizer.py` | Normalization and deduplication |
| `tests/unit/` | `test_promotions.py` | Reductions, what is new since the last search |
| `tests/unit/` | `test_dashboard_sections.py`, `test_mascot.py` | Dashboard sections, robot poses |
| `tests/integration/` | `test_agents.py` | Each agent on its own |
| `tests/integration/` | `test_core_improvements.py` | Request parsing, saved preferences, missing data, product pages and memory |
| `tests/integration/` | `test_serpapi_google_shopping.py` | SerpApi connector, with simulated answers |
| `tests/workflow/` | `test_orchestrator.py`, `test_workflow_graph.py` | Delegation, pauses, resuming |
| `tests/workflow/` | `test_shopping_assistant.py` | Conversation, with a simulated model |
| `tests/security/` | `test_purchase.py` | Cart, limits, authorization, expiry, duplicates, adapters, orders, audit, purchase workflow |
| `tests/security/` | `test_accounts.py`, `test_cookie.py` | Registration, sessions, recovery, roles, separate data, login cookie |
| `tests/security/` | `test_demo.py` | Separate visitors, search limits, Sandbox only |
| `tests/e2e/` | `test_ui_pages.py` | Every page in the four languages |
| `tests/e2e/` | `test_account_pages.py` | Account pages, private pages, administration, two people |
| `tests/e2e/` | `test_purchase_pages.py` | Cart, orders, statistics and dashboard screens |
| `tests/e2e/` | `test_insights.py` | Smart Value, trust, prices, promotions and their pages |
| `tests/contract/` | none | Planned: contract tests of SerpApi and Shopify |

`tests/fakes.py` holds the fake offers shared by the tests.
