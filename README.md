# Shopilot

**Your AI Shopping Co-Pilot.** Discover. Compare. Decide. Purchase.

An assistant you talk to: it asks what matters, searches live offers, explains its ranking, checks sellers, follows prices, and prepares purchases that only you can authorize. It is a multi-agent system: [LangGraph](https://github.com/langchain-ai/langgraph) runs the workflow, eleven specialized [SmolAgents](https://github.com/huggingface/smolagents) agents do the work, and rule-based, goal-based and utility-based engines compute every price check and score.

## Pages

| Page | What it is for |
|---|---|
| **Assistant** (home) | Talk to Shopilot, set a budget and a country, reopen recent searches, see price alerts |
| **Dashboard** | Remaining budget, cart, price alerts, recommended products, recent searches, agents |
| **Cart** | Quantities and totals by seller, verification, then your authorization |
| **Discover** | Search with filters, then narrow the results by price, brand and merchant without a new search |
| **Compare** | 2 to 4 products side by side; delivery, returns, warranty and seller rating on request |
| **Advice** | Best match, best value, best budget and best quality, with advantages, drawbacks and missing information |
| **Price watch** | Saved products, recorded prices, chart and target price |
| **Trust** | What the source says about a seller, Shopilot's own assessment, and what is unknown |
| **My orders** | Status, reference, tracking when the merchant supplies it, and a log of each purchase |
| **Insights** | Spending, monthly budget, price evolution |
| **Preferences** | Usual budget, brands, merchants, country, spending limits, ranking method and weights, memory |

The interface is available in French, English, Arabic (right-to-left) and German. Without a language model key it still works, in a simplified mode based on keywords.

## Purchases

| Way of buying | What happens | "Confirmed" means |
|---|---|---|
| **Sandbox** (default) | Full rehearsal, no money and no order, marked SANDBOX everywhere | Simulated |
| **Shopify**, if you configure a store | You pay on Shopify's secure page | Shopify says the order is paid |
| **Other sellers** | You are sent to the seller's site | Never: shown as "redirected, not verified" |

Nothing is bought without your authorization for the exact amount. Spending limits apply per purchase and per month. Shopilot never asks for a card number. The Shopify connection was tried against Shopify's public mock store and simulated answers, not yet against a real store.

Architecture, security and merchant integrations are detailed in the [technical documentation](docs/TECHNICAL.md).

## Project Structure

```
smartbuy-ai/
├── app.py                          # CLI entry point
├── agents/                         # SmolAgents specialists, one factory per file
│   ├── base.py                     # PolicyModel, RuleAgent, LLMAgent, HybridAgent
│   ├── preference_agent.py         # Message → mandatory and optional criteria
│   ├── search_agent.py             # Live offers, normalized and deduplicated
│   ├── filtering_agent.py          # Mandatory criteria, reason for each exclusion
│   ├── evaluation_agent.py         # Goal penalties and utility scores
│   ├── comparison_agent.py         # Strengths, weaknesses, price gap
│   ├── research_agent.py           # Specs, reviews, other sellers (on demand)
│   ├── trust_agent.py              # Seller, reviews, warranty, returns (on demand)
│   ├── price_agent.py              # Recorded prices, checked again on request
│   ├── checkout_agent.py           # Verifies and prepares a purchase, cannot authorize it
│   ├── order_agent.py              # References and status of the orders
│   └── recommendation_agent.py     # Final ranking, notable products, written advice
├── orchestration/
│   ├── graph.py                    # LangGraph workflow: branches, parallel searches, loops, pauses
│   ├── orchestrator.py             # Runs the graph, saves progress, resumes, builds the response
│   ├── planning.py                 # Which agents to call (model or keywords)
│   ├── shopping_assistant.py       # Conversation state
│   ├── shopping_workflow.py        # run_pipeline(): search without conversation
│   └── purchase_workflow.py        # Prepare, authorize or give up a purchase
├── checkout/                       # Purchases, without any language model
│   ├── checkout_manager.py         # prepare, authorize, execute
│   ├── purchase_authorization.py   # The person's agreement to one exact purchase
│   ├── order_manager.py            # News from the merchant or from the person
│   ├── payment_service.py          # Simulated payment, safe payment addresses
│   └── merchant_adapters/          # sandbox, shopify, redirect
├── security/                       # Purchase policy, spending limits, audit log
├── integrations/shopify_client.py  # Shopify Storefront and Admin APIs
├── services/                       # Business logic, no agent framework
│   ├── request_analyzer.py         # Keyword extraction (FR, EN, DE, AR)
│   ├── follow_up.py                # "cheaper", "more RAM", "rather Lenovo"
│   ├── request_preferences.py      # Saved preferences completed by the message
│   ├── search_strategy.py          # Which searches to run, how to widen them
│   ├── relaxation.py               # Smallest change to propose when nothing fits
│   ├── product_search.py           # Search and normalization
│   ├── rule_based_agent.py         # Eligibility engine
│   ├── goal_based_agent.py         # Goal penalty engine
│   ├── utility_agent.py            # Utility scoring engine
│   ├── product_evaluation.py       # Goal and utility engines combined
│   ├── product_comparison.py       # Comparison and best value for money
│   ├── smart_value.py              # Optional score: match, quality, price, trust, reviews
│   ├── trust_analysis.py           # Facts of the source, signals, missing information
│   ├── price_analysis.py           # Lowest, highest, verdict from recorded prices
│   ├── product_research_agent.py   # Product page, cached
│   ├── recommendation_builder.py   # Displayable results
│   ├── cart.py                     # Totals by seller
│   ├── demo.py                     # Public demo: separate visitors, limited searches
│   ├── shopping_stats.py           # Spending and budget
│   └── advice.py                   # Text templates, check of model-written text
├── tools/
│   ├── shopping_tools.py           # @tool functions given to the agents
│   ├── llm_client.py               # Claude and OpenAI-compatible models
│   ├── serpapi_google_shopping.py  # Live Google Shopping via SerpApi
│   ├── purchase_tools.py           # Tools of the checkout and order agents
│   ├── purchase_store.py           # Cart, authorizations, orders, audit log (SQLite)
│   ├── memory_store.py             # Favorites, prices, targets, history, preferences (SQLite)
│   └── product_normalizer.py       # Normalization and deduplication
├── models/
│   ├── agent_contracts.py          # AgentReport, OrchestrationPlan, ShoppingResponse...
│   ├── shopping_context.py         # Workspace shared by the agents of one request
│   ├── order.py                    # Cart, checkout, authorization, order
│   ├── customer_request.py         # Structured criteria
│   └── product.py                  # Product → Normalized → Scored
├── config/                         # Weights, brands, shops, settings, prompts, translations
├── tests/
│   ├── test_agents.py              # Each agent on its own
│   ├── test_orchestrator.py        # Delegation, fallbacks, full workflow
│   ├── test_workflow_graph.py      # Parallel searches, widening, validation, resuming
│   ├── test_shopping_assistant.py  # Conversation, with a simulated model
│   ├── test_insights.py            # Trust, prices, optional score and their pages
│   ├── test_purchase.py            # Cart, limits, authorization, merchants, orders
│   ├── test_purchase_pages.py      # Purchase screens
│   ├── test_demo.py                # Public demo
│   ├── test_ui_pages.py            # Interface (all pages, 4 languages)
│   └── ...                         # Engines, normalizer, SerpApi
├── .streamlit/config.toml          # Theme: colors, font, corners
├── ui/                             # Presentation only, no scoring logic
│   ├── streamlit_app.py            # Entry point: navigation and page frame
│   ├── layout.py                   # Session, navigation, language, titles, empty states, footer
│   ├── agent_view.py               # The agent's identity, live work and findings
│   ├── search.py                   # Search form, filters and sorting
│   ├── components.py               # Product cards, score, details, comparison table
│   ├── purchase.py                 # Checks, amounts and order statuses
│   ├── insights.py                 # Trust assessment and price history
│   ├── explanations.py             # "Why this product?" from the agents' scores
│   ├── styles.css, dark.css        # Design system, responsive rules, dark theme
│   └── views/
│       ├── 0_Decouvrir.py          # Search with filters, ranked results
│       ├── 1_Assistant_AI.py       # Home: the conversation with the agent
│       ├── 2_Comparaison.py        # Side-by-side comparison (2 to 4 products)
│       ├── 3_Preferences.py        # Budget, brands, merchants, ranking method, memory
│       ├── 4_Suivi_des_prix.py     # Saved products, recorded prices, targets
│       ├── 5_Recommandations.py    # Best match, value, budget and quality, with limits
│       ├── 6_Confiance.py          # Seller and reviews: known, assessed, missing
│       ├── 7_Tableau_de_bord.py    # Dashboard
│       ├── 8_Panier.py             # Cart, verification, authorization
│       ├── 9_Commandes.py          # Orders
│       └── 10_Statistiques.py      # Spending, budget, prices
├── docs/TECHNICAL.md               # Technical documentation
├── data/                           # Local memory and saved progress, created on first run (not in git)
└── requirements.txt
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

# Install
pip install -r requirements.txt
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
streamlit run ui/streamlit_app.py

# CLI mode
python app.py "laptop neuf, 16 Go RAM, SSD 512 Go, budget 1000€, livraison Belgique"

# Run tests
pytest tests/ -v
```

### 4. Use it

1. Open **http://localhost:8501** in your browser
2. Tell the assistant what you need in French, English, German or Arabic, naming shops if you like: "un smartphone chez Fnac et Amazon, max 400 euros"
3. Follow the agents at work, and answer when Shopilot asks a question or needs your agreement
4. Refine by talking: "moins cher", "plutôt Lenovo", "compare le 1 et le 3"
5. Open **Details** for specs, reviews and other sellers, or click the heart to save a product
6. Ask "le vendeur du 1 est-il fiable ?" or "historique des prix du 1", or open **Trust** and **Price watch**
7. Prefer filters? Use **Discover**, then **Compare** 2 to 4 products
8. Say "ajoute le 1 au panier" or use the cart button, then open **Cart** and rehearse the purchase in Sandbox

The connector uses the `google_shopping` engine and maps its `shopping_results` into the project product model. Results are live retailer offers surfaced by Google Shopping; they are not generated from a local product catalog. If the key is missing, SerpApi fails, or no usable offers are found, the app returns a clear message and does not use local demo products. Seller names and links are shown with results.

The CLI and Streamlit server log the search prompt and pipeline status. Search logs may contain the text you enter, so avoid including sensitive personal information.

## Public demo

By default the app has one shared profile: never publish it that way. With `SHOPILOT_DEMO=1`:

- each visitor gets a separate, temporary space, lost when the page is reloaded and deleted after about two days;
- only Sandbox purchases are possible, and the Shopify settings are ignored;
- paid requests are limited to 5 per visit and 20 per day for everyone, and a search repeated within an hour is free;
- no language model is called, so visitors cannot spend your credit.

On [Streamlit Community Cloud](https://share.streamlit.io), choose `ui/streamlit_app.py` and Python 3.13, then add these **Secrets** in Advanced settings before deploying:

```toml
SHOPILOT_DEMO = "1"
SERPAPI_API_KEY = "your-key"
```

Check that the "Public demo" banner is on every page before sharing the link. The limits can be changed with `SHOPILOT_DEMO_VISITOR_LIMIT` and `SHOPILOT_DEMO_DAILY_LIMIT`. Reloading the page starts a new visit, so the daily limit is the real protection. Its counter is a temporary file and can restart with the server: also watch your quota at SerpApi.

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

Validation and questions need someone to answer, so Discover and the command line skip them.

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

### Add an agent

1. Write the logic in `services/` and a tool factory in `tools/shopping_tools.py`.
2. Create `agents/my_agent.py` with a `create_my_agent(context)` factory.
3. Add its name to `AgentName`, to `ORDER` in `planning.py`, to `FACTORIES` and `TASKS` in `graph.py` and to `STEPS` in `shopping_workflow.py`, add its `doing_` and `did_` texts, and describe it in `ORCHESTRATOR_PROMPT`.

### Scoring with missing data

Google Shopping rarely provides battery life, warranty or shipping. A criterion no offer provides is ignored. If only some offers lack it, they get a neutral 50/100 for it. The UI shows "not provided".

What the user says in a message wins over saved preferences, which win over the defaults. A criterion the user stresses ("cheap", "long battery life") counts double before normalization.

### Optional Smart Value score

**Preferences > Ranking method** replaces the default ranking with a second formula, still computed in Python with adjustable weights: requirement match 35 %, quality 20 %, total price 20 %, seller trust 15 %, reviews 10 %. It runs after the usual engines, on the same eligible offers. An undocumented wish counts for half, and seller trust is only known once a product page has been read. Preferred brands and merchants count in the requirement match; they never exclude an offer.

### Trust and prices

- **Trust** separates what the source says (seller rating, stock, delivery, returns, warranty) from Shopilot's own signals, which follow fixed rules, and lists what is missing. It never calls an offer a fraud.
- **Price watch** only uses prices really seen: in a search, when a product is saved, or with "Check the price now". Below 3 records over 7 days it gives no verdict. There is no forecast.
- Alerts are checked while the app is open; nothing runs in the background. Prices are compared for the same seller, without shipping.

### Cost and privacy

- One search uses one SerpApi request, up to three when several shops or brands are named, and as many again if nothing is found; opening the details of a product or checking its seller uses one more, once per session for both. Each "Check the price now" uses one.
- A conversation message costs up to 3 model calls (a few more when an answer is invalid), a search from Discover 1. They are billed by the provider you configure, which receives your messages, saved notes and search results. Claude Opus 5.6 requires 30-day data retention. Search terms are sent to SerpApi.
- Checking a real purchase uses up to one SerpApi request per product; the Sandbox uses none.
- Favorites, recorded prices, cart, orders, history and preferences stay in `data/`, with the unfinished conversations. The app has a single local profile: do not host it for several users without the [demo mode](#public-demo). **Preferences > Memory** erases everything.

### Interface

- Light and dark themes follow the browser's setting.
- Teal marks actions and what the agents produced, amber marks ratings and points to check.
- A filter wins over the text of the search, which wins over saved preferences.
- Sorting only changes the display order: ranks and scores stay those of the agents. Scores compare products of the same search only.
- The grid shows 3 columns on desktop, 2 on tablet and 1 on phones.
- Pages live in `ui/views/`, not `ui/pages/`: Streamlit would load a `pages/` folder on its own and bypass the navigation bar.

### Translation (i18n)

All texts are in `config/translations.py`. Arabic switches the layout to right-to-left. To add a language, add it to `LANGUAGES` and to each entry of `T`.
