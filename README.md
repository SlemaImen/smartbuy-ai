# QAVYN

**Your shopping intelligence agent.** QAVYN doesn't simply ask "Where can I buy this cheaper?" It answers: **"Which product is actually worth my money?"**

An agent you talk to: it asks what matters, searches live offers, explains its ranking, checks sellers, follows prices, and prepares purchases that only you can authorize. It is a multi-agent system: [LangGraph](https://github.com/langchain-ai/langgraph) runs the workflow, eleven specialized [SmolAgents](https://github.com/huggingface/smolagents) agents do the work, and rule-based, goal-based and utility-based engines compute every price check and score.

## Pages

| Page | What it is for |
|---|---|
| **Home**, **Log in**, **Create account**, **Forgotten password** | The only pages open to a visitor who is not signed in |
| **Dashboard** (home once signed in) | A search that opens the assistant, price alerts, recommended products and why, offers and price history, latest promotions, figures, saved products, recent searches |
| **AI Shopping Assistant** | Talk to QAVYN, set a budget and a country, reopen recent searches, see price alerts |
| **Explore Products** | Search with filters, then narrow the results by price, brand and merchant without a new search |
| **Price Comparison** | 2 to 4 products side by side, with the reasons for each and a way to save the comparison; delivery, returns, warranty and seller rating on request |
| **Recommendations** | Best match, best value, best budget and best quality, with advantages, drawbacks and missing information |
| **Promotions** | Search only reduced offers, biggest reduction first; those new since the same search was last made are marked |
| **Wishlist** | Saved products, recorded prices, chart and target price |
| **Shopping Cart** | Quantities and totals by seller, verification, then your authorization |
| **Trust** | What the source says about a seller, QAVYN's own assessment, and what is unknown |
| **My orders** | Status, reference, tracking when the merchant supplies it, and a log of each purchase |
| **Insights** | Spending, monthly budget, price evolution |
| **Shopping History** | Past searches and saved comparisons |
| **My Profile** | Name, password, totals |
| **Administration** | For administrators: accounts, roles, registration, overall figures |
| **Settings** | Usual budget, brands, merchants, country, spending limits, ranking method and weights, memory |

The interface is available in English (the default), Arabic (right-to-left), French and German. Without a language model key it still works, in a simplified mode based on keywords.

## Accounts

Each person signs in and has their own database file, so searches, wishlist, comparisons, cart, orders and preferences are never shared. There are two roles, user and administrator.

```bash
# After creating your account in the app:
python scripts/accounts.py make-admin you@example.com    # name the first administrator
python scripts/accounts.py import-data you@example.com   # bring in the data saved before accounts existed
python scripts/accounts.py reset-code you@example.com    # recovery code when no SMTP server is set
```

Set the `SMTP_*` variables of `.env.example` to confirm addresses and send recovery codes by email. How it is protected: [SECURITY.md](docs/SECURITY.md#5-accounts-and-access).

## Purchases

| Way of buying | What happens | "Confirmed" means |
|---|---|---|
| **Sandbox** (default) | Full rehearsal, no money and no order, marked SANDBOX everywhere | Simulated |
| **Shopify**, if you configure a store | You pay on Shopify's secure page | Shopify says the order is paid |
| **Other sellers** | You are sent to the seller's site | Never: shown as "redirected, not verified" |

Nothing is bought without your authorization for the exact amount. Spending limits apply per purchase and per month. QAVYN never asks for a card number. The Shopify connection was tried against Shopify's public mock store and simulated answers, not yet against a real store.

The technical documentation is in `docs/`: [architecture](docs/ARCHITECTURE.md), [agents](docs/AGENTS.md), [data flow and merchant integrations](docs/DATA_FLOW.md), [security](docs/SECURITY.md).

## Project Structure

```
smartbuy-ai/
├── pyproject.toml                          # Package `qavyn` (in src/), the `qavyn` command, pytest settings
├── requirements.txt
├── src/qavyn/
│   ├── main.py                             # CLI entry point
│   ├── presentation/                       # Presentation only, no scoring logic
│   │   ├── streamlit/
│   │   │   ├── server.py                   # How to start the app: app.py plus the login cookie route
│   │   │   ├── app.py                      # Entry script: navigation and page frame
│   │   │   ├── session.py                  # Login session, access check of each page, cookie
│   │   │   ├── layout.py                   # Session, styles, language, titles, empty states, footer
│   │   │   ├── navigation.py               # The pages, the menu that links them, moving between them
│   │   │   ├── components/
│   │   │   │   ├── mascot.py               # The robot, at every size
│   │   │   │   ├── sidebar.py              # Signed-in person and logout
│   │   │   │   ├── auth_forms.py           # Frame and fields of the account pages
│   │   │   │   ├── agent_view.py           # The agent's identity, live work and findings
│   │   │   │   ├── search.py               # Search form, filters and sorting
│   │   │   │   ├── products.py             # Product cards, score, details, comparison table
│   │   │   │   ├── promotions.py           # Cards of the reduced offers
│   │   │   │   ├── ai_insights.py          # Dashboard: why the best product was chosen
│   │   │   │   ├── price_intelligence.py   # Dashboard: offers side by side, savings, price history
│   │   │   │   ├── purchase.py             # Checks, amounts and order statuses
│   │   │   │   ├── insights.py             # Trust assessment and price history
│   │   │   │   └── explanations.py         # "Why this product?" from the agents' scores
│   │   │   ├── views/
│   │   │   │   ├── landing.py, login.py, register.py, verify.py, recover.py  # Public pages
│   │   │   │   ├── profile.py, history.py  # Account, past searches and saved comparisons
│   │   │   │   ├── admin.py                # Administration
│   │   │   │   ├── assistant.py            # The conversation with the agent
│   │   │   │   ├── discover.py             # Search with filters, ranked results
│   │   │   │   ├── comparison.py           # Side-by-side comparison (2 to 4 products)
│   │   │   │   ├── recommendations.py      # Best match, value, budget and quality, with limits
│   │   │   │   ├── promotions.py           # Reduced offers, and which are new
│   │   │   │   ├── preferences.py          # Budget, brands, merchants, ranking method, memory
│   │   │   │   ├── price_watch.py          # Saved products, recorded prices, targets
│   │   │   │   ├── trust.py                # Seller and reviews: known, assessed, missing
│   │   │   │   ├── dashboard.py            # Dashboard
│   │   │   │   ├── cart.py                 # Cart, verification, authorization
│   │   │   │   ├── orders.py               # Orders
│   │   │   │   └── insights.py             # Spending, budget, prices
│   │   │   └── assets/                     # styles.css, dark.css (design system, responsive rules, dark theme), logos
│   │   └── api/                            # Planned: HTTP API (routes/, schemas/), nothing built yet
│   ├── application/                        # What the app does, no agent framework
│   │   ├── use_cases/
│   │   │   ├── manage_users.py             # What an administrator may do
│   │   │   ├── search_products.py          # Search and normalization
│   │   │   ├── research_product.py         # Product page, cached
│   │   │   ├── recommend_products.py       # Displayable results
│   │   │   ├── manage_cart.py              # Totals by seller
│   │   │   ├── purchase_products.py        # CheckoutManager: prepare, authorize, execute
│   │   │   └── manage_orders.py            # OrderManager: news from the merchant or from the person
│   │   ├── services/
│   │   │   ├── auth_service.py             # Registration, login, codes, passwords
│   │   │   ├── shopping_service.py         # Conversation state
│   │   │   ├── request_analyzer.py         # Keyword extraction (FR, EN, DE, AR)
│   │   │   ├── follow_up.py                # "cheaper", "more RAM", "rather Lenovo"
│   │   │   ├── preference_service.py       # Saved preferences completed by the message
│   │   │   ├── search_strategy.py          # Which searches to run, how to widen them
│   │   │   ├── relaxation.py               # Smallest change to propose when nothing fits
│   │   │   ├── shopping_stats.py           # Spending and budget
│   │   │   └── advice.py                   # Text templates, check of model-written text
│   │   ├── workflows/
│   │   │   ├── shopping_workflow.py        # run_pipeline(): search without conversation
│   │   │   └── purchase_workflow.py        # Prepare, authorize or give up a purchase
│   │   └── dto/
│   │       ├── agent_result.py             # AgentReport, OrchestrationPlan, ShoppingResponse...
│   │       └── shopping_context.py         # Workspace shared by the agents of one request
│   ├── domain/                             # Business rules, without any language model
│   │   ├── entities/
│   │   │   ├── product.py                  # Product → Normalized → Scored
│   │   │   └── order.py                    # Cart, checkout, authorization, order
│   │   ├── value_objects/
│   │   │   └── shopping_criteria.py        # Structured criteria
│   │   ├── engines/
│   │   │   ├── eligibility_engine.py       # Eligibility engine
│   │   │   ├── goal_engine.py              # Goal penalty engine
│   │   │   ├── utility_engine.py           # Utility scoring engine
│   │   │   ├── ranking_engine.py           # Goal and utility engines combined
│   │   │   └── smart_value.py              # Optional score: match, quality, price, trust, reviews
│   │   ├── services/
│   │   │   ├── product_normalizer.py       # Normalization and deduplication
│   │   │   ├── comparison_service.py       # Comparison and best value for money
│   │   │   ├── trust_service.py            # Facts of the source, signals, missing information
│   │   │   └── price_service.py            # Lowest, highest, verdict from recorded prices
│   │   ├── policies/
│   │   │   └── purchase_policy.py          # What a purchase must respect, checked twice
│   │   └── repositories/                   # Planned: storage interfaces; the stores are used directly for now
│   ├── ai/
│   │   ├── orchestration/
│   │   │   ├── graph.py                    # LangGraph workflow: branches, parallel searches, loops, pauses
│   │   │   ├── state.py                    # What one conversation turn carries from step to step
│   │   │   ├── nodes.py                    # The steps of the workflow, FACTORIES, TASKS, run_agent()
│   │   │   ├── routing.py                  # Where the workflow goes next
│   │   │   ├── checkpoints.py              # Progress saved after each step
│   │   │   ├── orchestrator.py             # Runs the graph, saves progress, resumes, builds the response
│   │   │   └── planning.py                 # Which agents to call (model or keywords)
│   │   ├── agents/                         # SmolAgents specialists, one factory per file (see "How the agents are created")
│   │   │   ├── base.py                     # PolicyModel, RuleAgent, LLMAgent, HybridAgent
│   │   │   ├── preference_agent.py         # Message → mandatory and optional criteria
│   │   │   ├── search_agent.py             # Live offers, normalized and deduplicated
│   │   │   ├── filtering_agent.py          # Mandatory criteria, reason for each exclusion
│   │   │   ├── evaluation_agent.py         # Goal penalties and utility scores
│   │   │   ├── comparison_agent.py         # Strengths, weaknesses, price gap
│   │   │   ├── research_agent.py           # Specs, reviews, other sellers (on demand)
│   │   │   ├── trust_agent.py              # Seller, reviews, warranty, returns (on demand)
│   │   │   ├── price_agent.py              # Recorded prices, checked again on request
│   │   │   ├── checkout_agent.py           # Verifies and prepares a purchase, cannot authorize it
│   │   │   ├── order_agent.py              # References and status of the orders
│   │   │   └── recommendation_agent.py     # Final ranking, notable products, written advice
│   │   ├── tools/
│   │   │   ├── search_tool.py              # Tool of the search agent
│   │   │   ├── filtering_tool.py           # Tool of the filtering agent
│   │   │   ├── evaluation_tool.py          # Tool of the evaluation agent
│   │   │   ├── comparison_tool.py          # Tool of the comparison agent
│   │   │   ├── research_tool.py            # Tool of the research agent
│   │   │   ├── trust_tool.py               # Tool of the trust agent
│   │   │   ├── price_tool.py               # Tool of the price agent
│   │   │   ├── recommendation_tool.py      # Tool of the recommendation agent, and the displayable result
│   │   │   ├── checkout_tool.py            # Tool of the checkout agent
│   │   │   ├── order_tool.py               # Tool of the order agent
│   │   │   └── reporting.py                # Report and product page shared by the agent tools
│   │   ├── prompts/prompts.py              # One prompt per agent, and the planner's
│   │   ├── memory/                         # Planned: preferences and history live in infrastructure/persistence for now
│   │   └── guardrails/                     # Planned: today's checks are in the prompts and application/services/advice.py
│   │       ├── input_guardrail.py          # Planned: checks on the person's message (comments only)
│   │       └── output_guardrail.py         # Planned: checks on the agent's reply (comments only)
│   ├── infrastructure/
│   │   ├── demo.py                         # Public demo: separate visitors, limited searches
│   │   ├── external/
│   │   │   ├── serpapi/google_shopping.py  # Live Google Shopping via SerpApi
│   │   │   ├── shopify/shopify_client.py   # Shopify Storefront and Admin APIs
│   │   │   ├── llm/llm_client.py           # Claude and OpenAI-compatible models
│   │   │   └── merchants/                  # base_adapter, sandbox, shopify, redirect
│   │   │       └── payment_service.py      # Simulated payment, safe payment addresses
│   │   ├── persistence/
│   │   │   ├── sqlite/database.py          # Small SQLite helper shared by the stores
│   │   │   ├── repositories/
│   │   │   │   ├── purchase_store.py       # Cart, authorizations, orders, audit log (SQLite)
│   │   │   │   └── memory_store.py         # Favorites, prices, targets, history, preferences (SQLite)
│   │   │   └── postgres/                   # Planned: the app runs on SQLite
│   │   ├── cache/                          # Planned
│   │   ├── messaging/                      # Planned
│   │   └── monitoring/                     # Planned
│   ├── security/
│   │   ├── access_control.py               # Roles and permissions
│   │   ├── authorization.py                # The person's agreement to one exact purchase
│   │   ├── spending_limits.py              # Maximum amounts per purchase and per month
│   │   └── audit.py                        # Audit log of every purchase step
│   └── config/
│       ├── settings.py                     # Currency, countries, project root
│       ├── ranking.py                      # Default scoring weights
│       ├── brands.py, stores.py            # Brands and shops recognized in a message
│       ├── translations.py                 # All interface texts
│       └── logging.py                      # Logging setup of the entry points
├── tests/
│   ├── unit/                               # Engines and normalizer
│   │   └── test_scoring.py, test_rules.py, test_goal_agent.py, test_normalizer.py
│   ├── integration/
│   │   ├── test_agents.py                  # Each agent on its own
│   │   ├── test_core_improvements.py       # Request parsing, saved preferences, missing data, memory
│   │   └── test_serpapi_google_shopping.py # SerpApi connector, with simulated answers
│   ├── workflow/
│   │   ├── test_orchestrator.py            # Delegation, fallbacks, full workflow
│   │   ├── test_workflow_graph.py          # Parallel searches, widening, validation, resuming
│   │   └── test_shopping_assistant.py      # Conversation, with a simulated model
│   ├── security/
│   │   ├── test_purchase.py                # Cart, limits, authorization, merchants, orders
│   │   └── test_demo.py                    # Public demo
│   ├── e2e/
│   │   ├── test_ui_pages.py                # Interface (all pages, 4 languages)
│   │   ├── test_purchase_pages.py          # Purchase screens
│   │   └── test_insights.py                # Trust, prices, optional score and their pages
│   └── contract/                           # Planned: contract tests of SerpApi and Shopify
├── .streamlit/config.toml                  # Theme: colors, font, corners
├── docs/
│   ├── ARCHITECTURE.md                     # Layers, installation, environment variables, tests
│   ├── AGENTS.md                           # The agents and how to add one
│   ├── DATA_FLOW.md                        # Workflow, ranking, checkout, merchants, order statuses
│   ├── SECURITY.md                         # Authorization, spending limits, audit, demo mode
│   └── ADR/                                # Architecture decision records
├── migrations/                             # Empty for now
├── scripts/accounts.py                     # First administrator, recovery code, import of older data
└── data/                                   # Local memory and saved progress, created on first run (not in git)
```

## Quick Start

### 1. Install dependencies

```bash
git clone https://github.com/SlemaImen/smartbuy-ai.git
cd smartbuy-ai

# Create and activate a virtual environment (recommended)
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

# Install the dependencies, then the `qavyn` package itself (it lives in src/)
pip install -r requirements.txt
pip install -e .
```

### 2. Configure API keys

Copy `.env.example` to `.env` and add your keys. Never put real keys in `.env.example`.

```powershell
Copy-Item .env.example .env
# Edit .env and set:
#   SERPAPI_API_KEY   — required, for Google Shopping search (https://serpapi.com/manage-api-key)
# and, optionally, one language model for the agents:
#   ANTHROPIC_API_KEY — Claude (https://platform.claude.com), or
#   OPENAI_API_KEY    — OpenAI or a compatible API (OPENAI_API_BASE, MODEL_ID)
# and, optionally, a Shopify store: SHOPIFY_STORE_DOMAIN (see .env.example)
```

### 3. Run the app

```bash
# Streamlit UI (opens in browser at http://localhost:8501)
streamlit run src/qavyn/presentation/streamlit/server.py

# CLI mode (or: python -m qavyn.main "...")
qavyn "laptop neuf, 16 Go RAM, SSD 512 Go, budget 1000€, livraison Belgique"

# Run tests
pytest
```

### 4. Use it

1. Open **http://localhost:8501** in your browser
2. Tell the assistant what you need in French, English, German or Arabic, naming shops if you like: "un smartphone chez Fnac et Amazon, max 400 euros"
3. Follow the agents at work, and answer when QAVYN asks a question or needs your agreement
4. Refine by talking: "moins cher", "plutôt Lenovo", "compare le 1 et le 3"
   - Or press **Speak** and say it: the message is sent when you stop talking, and the answer is read aloud. **Listen to the reply** reads any other answer.
5. Open **Details** for specs, reviews and other sellers, or click the heart to save a product
6. Ask "le vendeur du 1 est-il fiable ?" or "historique des prix du 1", or open **Trust** and **Wishlist**
7. Prefer filters? Use **Explore Products**, then compare 2 to 4 products in **Price Comparison**
8. Look for reductions in **Promotions**; repeat the same search later to see the new ones
9. Say "ajoute le 1 au panier" or use the cart button, then open **Shopping Cart** and rehearse the purchase in Sandbox

The connector uses the `google_shopping` engine and maps its `shopping_results` into the project product model. Results are live retailer offers surfaced by Google Shopping; they are not generated from a local product catalog. If the key is missing, SerpApi fails, or no usable offers are found, the app returns a clear message and does not use local demo products. Seller names and links are shown with results.

The CLI and Streamlit server log the search prompt and pipeline status. Search logs may contain the text you enter, so avoid including sensitive personal information.

## Public demo

The demo has no accounts: visitors try the app without signing in. With `QAVYN_DEMO=1`:

- each visitor gets a separate, temporary space, lost when the page is reloaded and deleted after about two days;
- only Sandbox purchases are possible, and the Shopify settings are ignored;
- paid requests are limited to 5 per visit and 20 per day for everyone, and a search repeated within an hour is free;
- no language model is called, so visitors cannot spend your credit.

On [Streamlit Community Cloud](https://share.streamlit.io), choose `src/qavyn/presentation/streamlit/app.py` as the main file path and Python 3.13 (an app deployed before the move to `src/qavyn/` must change its main file path to this one), then add these **Secrets** in Advanced settings before deploying:

```toml
QAVYN_DEMO = "1"
SERPAPI_API_KEY = "your-key"
```

Check that the "Public demo" banner is on every page before sharing the link. The limits can be changed with `QAVYN_DEMO_VISITOR_LIMIT` and `QAVYN_DEMO_DAILY_LIMIT`. Reloading the page starts a new visit, so the daily limit is the real protection. Its counter is a temporary file and can restart with the server: also watch your quota at SerpApi.

## Demo core and private core

This repository contains a simple demo version of the prompts, default weights and scoring engines. The full version is in a private package, `qavyn_core`. The app runs with either one: when the package is installed, `config/core.py` uses it in place of the demo modules. Set `QAVYN_CORE=demo` to keep the demo version.

## Guardrails (planned)

Two files in `src/qavyn/ai/guardrails/` list the checks to write. They contain comments only: **no check is active yet**, and the app behaves as before.

| File | When | Planned checks |
|---|---|---|
| `input_guardrail.py` | Before the agents see the person's message | Length, prompt injection, personal data, topic, forbidden products |
| `output_guardrail.py` | Before the person sees or hears the reply | Prices, products and sellers taken from the results, links, secrets, false promises, content, language |

Until then, the rules are in the prompts (`ai/prompts/`) and in `application/services/advice.py`.

## Security notes and future MCP integration

This project does not currently use MCP. MCP (Model Context Protocol) can connect an AI application to tools and data sources, but MCP by itself does not prevent attacks. Treat any future MCP server and its tool outputs as untrusted, and add security controls around the connection.

Recommended safeguards before adding MCP:

- **Limit capabilities:** expose only the specific product-search tools needed. Use read-only access; do not expose shell, arbitrary file access, or purchase/account actions.
- **Validate every call:** define strict argument schemas, constrain query length and result limits, and allowlist supported regions and upstream services. Reject unexpected arguments.
- **Protect the connection:** run a local server with the minimum OS permissions, or require authenticated, encrypted connections for remote servers. Restrict network access to trusted clients.
- **Protect credentials:** keep SerpApi and any MCP credentials in `.env` for local development or a secrets manager in deployment. Never send secrets to prompts, tool outputs, or logs; rotate any key that may have been exposed.
- **Treat content as data:** merchant titles, descriptions, reviews, and search results can contain prompt-injection text. Do not follow instructions found in product content or let that content trigger additional tools.
- **Require confirmation for side effects:** keep searches read-only. If cart, account, or purchase features are introduced, require explicit user confirmation and authorization for each action.
- **Log safely:** record tool name, outcome, duration, and request ID, but redact API keys and avoid retaining full user prompts or merchant content in production logs.
- **Review dependencies and servers:** use trusted, pinned MCP server packages; update them regularly and review requested permissions before enabling a server.

Start with a single read-only search tool that accepts a validated query and returns a bounded list of product offers. Add more tools only when there is a clear need and each has an explicit permission boundary.

## Architecture

```mermaid
flowchart TD
    M([Message]) --> P[plan]
    P -->|information missing| Q[/ask_user: waits/]
    Q --> P
    P --> R[remember] --> A1[Preference Agent]
    A1 --> PS[prepare_search]
    PS --> S1[Search Agent: shop 1] & S2[Search Agent: shop 2]
    S1 & S2 --> MS[merge_searches]
    MS -->|nothing found, once| B[broaden] --> S1
    MS -->|every search failed| F[/search_failed: waits/] --> PS
    MS --> FI[Filtering Agent]
    FI -->|all excluded, a small change helps| X[/relax: waits for a yes/] --> FI
    FI --> E[Evaluation Agent] --> C[Comparison Agent] --> W[Recommendation Agent] --> Z([Response])
    R --> C & D[Research, Trust or Price Agent]
    D --> W
```

LangGraph decides **what runs next**; the SmolAgents agents decide **how to do their part**. Boxes with slanted sides pause the workflow until the person answers.

### What LangGraph adds

| Feature | Behavior |
|---|---|
| Resume | Progress is saved after each step in `data/smartbuy-checkpoints.db`. After a crash, a restart or a failed search, the turn continues where it stopped and finished searches are not paid again. |
| Human validation | If every offer is excluded but a small change would help (budget up to +50 %, storage, RAM, condition, shop, brand), the assistant proposes it and waits. It never changes a mandatory criterion on its own. |
| Parallel searches | One search per shop named in the message, else one per brand when 2 or 3 are named. Three at most, because each is a paid request. |
| Loop | A search without any result is repeated once with more general words, and the answer says so. |

Validation and questions need someone to answer, so Explore Products and the command line skip them.

### Who is called

The first node makes a plan. The graph then calls the agents in order and checks each report.

| Request | Agents |
|---|---|
| "smartphone, max 400 euros", "cheaper" | preference → search → filtering → evaluation → recommendation |
| "compare the best smartphones under 400" | the same, with comparison before recommendation |
| "compare 1 and 3" (on screen) | comparison → recommendation* |
| "reviews of number 2" | research → recommendation* |
| "is the seller of number 1 reliable?" | trust → recommendation* |
| "price history of 1" | price → recommendation* |
| "which one has the most RAM?" | recommendation* |
| "buy number 1" (on screen) | none: added to the cart, nothing is bought |
| "my orders" | orders |
| "Check and prepare" on the cart page | checkout → waits for the authorization → orders |
| "thanks", missing budget | none: direct answer or one question |

\* Only with a language model. An empty search skips filtering and evaluation.

### How agents communicate

- **Data** goes through `ShoppingContext`. Prices, scores and links never pass through a model, so it cannot alter them.
- **Control** goes through the graph: each node calls one agent, which returns an `AgentReport` (status, summary, error code). The context is plain JSON between two nodes, so it can be saved.
- **The interface** receives a `ShoppingResponse`.

### Where a language model is used

| Agent | Type | Model calls |
|---|---|---|
| Planner | `LLMAgent` | 1, for the plan |
| Preference | `HybridAgent` | 1 |
| Recommendation | `HybridAgent` | 1, in a conversation |
| Search, filtering, evaluation, comparison, research, trust, price, checkout, orders | `RuleAgent` | 0 |

`PolicyModel` is a SmolAgents `Model` whose next call is decided by Python: these agents keep the SmolAgents loop and error handling without paying for a model. `CodeAgent` is deliberately not used, because it would run model-written code after reading third-party text.

### Errors and fallbacks

- A model answer must match its Pydantic contract. An invalid one is sent back once, then keywords or a template take over.
- Written advice that cites an unknown product or an amount absent from the data is rejected.
- If the model fails at any step, the rest of the turn runs without it and the interface says so.
- If an agent fails, the chain stops with a clear message. A failed comparison keeps the ranking.

### How the agents are created

Every agent is a SmolAgents `ToolCallingAgent` built from four pieces, each in its own file under `src/qavyn/`. The Search Agent is the simplest example.

| Piece | File | Role |
|---|---|---|
| Logic | [application/use_cases/search_products.py](src/qavyn/application/use_cases/search_products.py) | Plain Python, no agent framework: search, normalize, deduplicate |
| Tool | [ai/tools/search_tool.py](src/qavyn/ai/tools/search_tool.py) | Wraps the logic in a SmolAgents `@tool` bound to the request |
| Prompt | [ai/prompts/prompts.py](src/qavyn/ai/prompts/prompts.py) | `SEARCH_PROMPT`: role, tool, output |
| Factory | [ai/agents/search_agent.py](src/qavyn/ai/agents/search_agent.py) | Assembles the agent from its tool, name, description and prompt |

**1. The tool.** A factory receives the `ShoppingContext` of the request and returns a `@tool` that closes over it. The tool takes no argument: it reads its input from the context, writes its result there, and returns only a short JSON `AgentReport`. Products therefore never travel through a model.

```python
# src/qavyn/ai/tools/search_tool.py
from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.search_products import find_products


def search_tool(context: ShoppingContext) -> Tool:
    @tool
    def search_offers() -> str:
        """Search live offers for the structured request, then normalize and deduplicate them."""
        outcome = find_products(context.effective_request)      # logic from application/use_cases/
        context.found = outcome.products                        # data stays in the context
        return report(context, "search_agent", status="ok" if outcome.products else "empty",
                      summary=f"{len(outcome.products)} offers", data={"found": len(outcome.products)})

    return search_offers
```

**2. The factory.** One `create_x_agent(context)` function per file gives the agent its tool, name, description and prompt.

```python
# src/qavyn/ai/agents/search_agent.py
from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import SEARCH_PROMPT
from qavyn.ai.tools.search_tool import search_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "search_agent"
DESCRIPTION = "Searches live offers for the structured request and normalizes them."


def create_search_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=search_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=SEARCH_PROMPT,
    )
```

**3. The base class.** [ai/agents/base.py](src/qavyn/ai/agents/base.py) defines the three kinds of agent the factories choose from:

| Class | Model | How it runs |
|---|---|---|
| `RuleAgent` | `PolicyModel`, where Python picks the next tool call | Step 1 calls its single tool, step 2 returns the tool's report as the final answer. No model call; a tool error becomes an `error` report. |
| `LLMAgent` | Claude or an OpenAI-compatible model | Its only tool is a `final_answer` whose inputs are a Pydantic schema. An invalid answer is sent back once; `ask()` returns `None` if the model is missing or still wrong. |
| `HybridAgent` | Same as `LLMAgent` | Calls `ask()`, and runs a rule-based `fallback` when it returns `None`, so it always reports. The report is then marked `used_fallback`. |

Nine of the eleven agents, the Search Agent included, are `RuleAgent`s built this way. The Preference and Recommendation agents pick their class when they are created, depending on whether a model is available:

```python
# src/qavyn/ai/agents/preference_agent.py
def create_preference_agent(context: ShoppingContext):
    model = model_for(context)                # None without an API key, or after a model failure
    if model is None:
        return RuleAgent(context, NAME, DESCRIPTION, read_criteria)        # keywords only

    return HybridAgent(
        context, NAME, DESCRIPTION, PREFERENCE_PROMPT, ExtractedRequest, accept, model,
        task=lambda: _task(context),                  # the JSON the model receives
        fallback=lambda: _from_keywords(context),     # used if the model fails mid-run
    )
```

The planner in [ai/orchestration/planning.py](src/qavyn/ai/orchestration/planning.py) is a plain `LLMAgent` that returns an `OrchestrationPlan`; keywords replace it without a model.

**4. Registration and call.** [ai/orchestration/nodes.py](src/qavyn/ai/orchestration/nodes.py) maps each agent name to its factory in `FACTORIES` and to a one-line task in `TASKS`. Agents are not kept alive: a graph node builds a fresh one for the current context, calls it, and reads its report.

```python
# src/qavyn/ai/orchestration/nodes.py, in run_agent()
agent = FACTORIES[name](context)       # e.g. create_search_agent(context)
agent(TASKS[name])                     # "Search live offers for the structured request."
report = context.last_report(name)     # AgentReport: status, summary, error_code, data
```

`run_agent()` never raises: a crash or a missing report becomes an `error` report, and the graph decides what to do next. The Checkout and Order agents are built the same way, with one extra argument, the manager from `application/use_cases/` (`CheckoutManager` or `OrderManager`) that their tool calls.

### Add an agent

1. Write the logic in `src/qavyn/application/` or `src/qavyn/domain/` and a tool factory in its own file, `src/qavyn/ai/tools/my_tool.py`.
2. Write `MY_PROMPT` in `src/qavyn/ai/prompts/prompts.py`: the role of the agent, its tool, what it returns.
3. Create `src/qavyn/ai/agents/my_agent.py` with a `create_my_agent(context)` factory that gives the agent its tool, name, description and prompt.
4. Add its name to `AgentName` in `application/dto/agent_result.py`, to `ORDER` in `ai/orchestration/planning.py`, to `FACTORIES` and `TASKS` in `ai/orchestration/nodes.py` and to `STEPS` in `application/workflows/shopping_workflow.py`, add its `doing_` and `did_` texts, and describe it in `ORCHESTRATOR_PROMPT`.

### Scoring with missing data

Google Shopping rarely provides battery life, warranty or shipping. A criterion no offer provides is ignored. The UI shows "not provided".

What the user says in a message wins over saved preferences, which win over the defaults. A criterion the user stresses ("cheap", "long battery life") counts more.

### Optional Smart Value score

**Preferences > Ranking method** replaces the default ranking with a second formula, still computed in Python with adjustable weights: requirement match, quality, total price, seller trust and reviews. It runs after the usual engines, on the same eligible offers. Seller trust is only known once a product page has been read. Preferred brands and merchants count in the requirement match; they never exclude an offer.

### Trust and prices

- **Trust** separates what the source says (seller rating, stock, delivery, returns, warranty) from QAVYN's own signals, which follow fixed rules, and lists what is missing. It never calls an offer a fraud.
- The **Wishlist** only uses prices really seen: in a search, when a product is saved, or with "Check the price now". Below 3 records over 7 days it gives no verdict. There is no forecast.
- **Promotions** show the earlier price the seller announces, always named as such because it may be inflated, beside the prices QAVYN recorded itself. Offers without a real reduction are dropped, even when Google lists them as on sale. A reduction never changes a score or a rank.
- Alerts are checked while the app is open; nothing runs in the background. Prices are compared for the same seller, without shipping.

### Cost and privacy

- One search uses one SerpApi request, up to three when several shops or brands are named, and as many again if nothing is found; opening the details of a product or checking its seller uses one more, once per session for both. Each "Check the price now" uses one, and so does each search on the Promotions page. Opening a page never uses any.
- A conversation message costs up to 3 model calls (a few more when an answer is invalid), a search from Explore Products 1. They are billed by the provider you configure, which receives your messages, saved notes and search results. Claude Opus 5.6 requires 30-day data retention. Search terms are sent to SerpApi.
- Checking a real purchase uses up to one SerpApi request per product; the Sandbox uses none.
- Voice uses the browser's own speech recognition and voices: no key and no cost, and QAVYN receives only the text. The browser may send the sound to its maker (Chrome sends it to Google). Dictation needs Chrome, Edge or Safari on https or localhost.
- Favorites, recorded prices, cart, orders, history and preferences stay in `data/`, with the unfinished conversations. The app has a single local profile: do not host it for several users without the [demo mode](#public-demo). **Preferences > Memory** erases everything.

### Interface

- Light and dark themes follow the browser's setting.
- Blue marks actions, purple what the agents produced, green a good result, amber ratings and points to check.
- The robot keeps the same look everywhere; its pose tells what is happening (searching, comparing, recommending, celebrating).
- `server.py` loads the libraries of the agents in the background at start-up, which takes 10 to 15 seconds; a personal page opened before that waits for them.
- A filter wins over the text of the search, which wins over saved preferences.
- Sorting only changes the display order: ranks and scores stay those of the agents. Scores compare products of the same search only.
- The grid shows 3 columns on desktop, 2 on tablet and 1 on phones.
- Pages live in `src/qavyn/presentation/streamlit/views/`, not in a `pages/` folder: Streamlit would load a `pages/` folder next to the app on its own and bypass the navigation bar.

### Translation (i18n)

All texts are in `src/qavyn/config/translations.py`. Arabic switches the layout to right-to-left. To add a language, add it to `LANGUAGES` and to each entry of `T`.
