# SmartBuy AI

A personal shopping assistant you talk to: it asks what matters, searches live offers, shows them with images, refines on request and remembers your favorites. It is a multi-agent system built with [SmolAgents](https://github.com/huggingface/smolagents): an **Orchestrator Agent** delegates to seven specialized agents, and rule-based, goal-based and utility-based engines compute every price check and score.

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
│   └── recommendation_agent.py     # Final ranking, notable products, written advice
├── orchestration/
│   ├── orchestrator.py             # OrchestratorAgent: delegation, checks, response
│   ├── planning.py                 # Which agents to call (model or keywords)
│   ├── shopping_assistant.py       # Conversation state
│   └── shopping_workflow.py        # run_pipeline(): search without conversation
├── services/                       # Business logic, no agent framework
│   ├── request_analyzer.py         # Keyword extraction (FR, EN, DE, AR)
│   ├── follow_up.py                # "cheaper", "more RAM", "rather Lenovo"
│   ├── request_preferences.py      # Saved preferences completed by the message
│   ├── product_search.py           # Search and normalization
│   ├── rule_based_agent.py         # Eligibility engine
│   ├── goal_based_agent.py         # Goal penalty engine
│   ├── utility_agent.py            # Utility scoring engine
│   ├── product_evaluation.py       # Goal and utility engines combined
│   ├── product_comparison.py       # Comparison and best value for money
│   ├── product_research_agent.py   # Product page, cached
│   ├── recommendation_builder.py   # Displayable results
│   └── advice.py                   # Text templates, check of model-written text
├── tools/
│   ├── shopping_tools.py           # @tool functions given to the agents
│   ├── llm_client.py               # Claude and OpenAI-compatible models
│   ├── serpapi_google_shopping.py  # Live Google Shopping via SerpApi
│   ├── memory_store.py             # Favorites, history, preferences (SQLite)
│   └── product_normalizer.py       # Normalization and deduplication
├── models/
│   ├── agent_contracts.py          # AgentReport, OrchestrationPlan, ShoppingResponse...
│   ├── shopping_context.py         # Workspace shared by the agents of one request
│   ├── customer_request.py         # Structured criteria
│   └── product.py                  # Product → Normalized → Scored
├── config/                         # Weights, brands, settings, prompts, translations
├── tests/
│   ├── test_agents.py              # Each agent on its own
│   ├── test_orchestrator.py        # Delegation, fallbacks, full workflow
│   ├── test_shopping_assistant.py  # Conversation, with a simulated model
│   ├── test_ui_pages.py            # Interface (all pages, 4 languages)
│   └── ...                         # Engines, normalizer, SerpApi
├── .streamlit/config.toml          # Theme: colors, font, corners
├── ui/                             # Presentation only, no scoring logic
│   ├── streamlit_app.py            # Entry point: navigation and page frame
│   ├── layout.py                   # Session, navigation, language, titles, empty states, footer
│   ├── search.py                   # Search form, filters and sorting
│   ├── components.py               # Product cards, score, details, comparison table
│   ├── explanations.py             # "Why this product?" from the agents' scores
│   ├── styles.css                  # Design system and responsive rules
│   └── views/
│       ├── 0_Decouvrir.py          # Home: search, filters, ranked results
│       ├── 1_Assistant_AI.py       # Chat with product cards and analysis
│       ├── 2_Comparaison.py        # Side-by-side comparison (2 to 4 products)
│       ├── 3_Preferences.py        # Country, criteria weights, memory
│       └── 4_Favoris.py            # Saved products
├── data/smartbuy.db                # Local memory, created on first run (not in git)
└── requirements.txt
```

## Quick Start

### 1. Install dependencies

```bash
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
2. On **Discover**, describe what you need in French, English, German or Arabic, and add filters if you like (budget, condition, brand, RAM, storage, country)
3. Read **Why this product?** on each card, sort the results, and click **Compare** on 2 to 4 products
4. Open **Assistant** to refine by talking: "moins cher", "plutôt Lenovo", "compare le 1 et le 3"
5. Open **Details** for specs, reviews and other sellers, or click the heart to save a product

The connector uses the `google_shopping` engine and maps its `shopping_results` into the project product model. Results are live retailer offers surfaced by Google Shopping; they are not generated from a local product catalog. If the key is missing, SerpApi fails, or no usable offers are found, the app returns a clear message and does not use local demo products. Seller names and links are shown with results.

The CLI and Streamlit server log the search prompt and pipeline status. Search logs may contain the text you enter, so avoid including sensitive personal information.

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
    UI[Streamlit UI / CLI] -->|message| O{{Orchestrator Agent}}
    O -->|1. plan| P[Language model or keywords]
    O --> A1[User Preference Agent]
    O --> A2[Product Search Agent]
    O --> A3[Product Filtering Agent]
    O --> A4[Product Evaluation Agent]
    O --> A5[Product Comparison Agent]
    O --> A6[Product Research Agent]
    O --> A7[Recommendation Agent]
    A1 & A2 & A3 & A4 & A5 & A6 & A7 <-->|data| C[(ShoppingContext)]
    A1 & A2 & A3 & A4 & A5 & A6 & A7 -->|AgentReport| O
    A2 --> S1[SerpApi]
    A6 --> S1
    A3 --> S2[Rule engine]
    A4 --> S3[Goal + utility engines]
    O -->|ShoppingResponse| UI
```

### Who is called

The orchestrator first makes a plan, then delegates in order and checks each report.

| Request | Agents |
|---|---|
| "smartphone, max 400 euros", "cheaper" | preference → search → filtering → evaluation → recommendation |
| "compare the best smartphones under 400" | the same, with comparison before recommendation |
| "compare 1 and 3" (on screen) | comparison → recommendation* |
| "reviews of number 2" | research → recommendation* |
| "which one has the most RAM?" | recommendation* |
| "thanks", missing budget | none: direct answer or one question |

\* Only with a language model. An empty search skips filtering and evaluation.

### How agents communicate

- **Data** goes through `ShoppingContext`. Prices, scores and links never pass through a model, so it cannot alter them.
- **Control** goes through SmolAgents calls: the specialists are the `managed_agents` of the orchestrator, and each returns an `AgentReport` (status, summary, error code).
- **The interface** receives a `ShoppingResponse`.

### Where a language model is used

| Agent | Type | Model calls |
|---|---|---|
| Orchestrator | `ToolCallingAgent` + `PolicyModel` | 1, for the plan |
| Preference | `HybridAgent` | 1 |
| Recommendation | `HybridAgent` | 1, in a conversation |
| Search, filtering, evaluation, comparison, research | `RuleAgent` | 0 |

`PolicyModel` is a SmolAgents `Model` whose next call is decided by Python: these agents keep the SmolAgents loop and error handling without paying for a model. `CodeAgent` is deliberately not used, because it would run model-written code after reading third-party text.

### Errors and fallbacks

- A model answer must match its Pydantic contract. An invalid one is sent back once, then keywords or a template take over.
- Written advice that cites an unknown product or an amount absent from the data is rejected.
- If the model fails at any step, the rest of the turn runs without it and the interface says so.
- If an agent fails, the chain stops with a clear message. A failed comparison keeps the ranking.

### Add an agent

1. Write the logic in `services/` and a tool factory in `tools/shopping_tools.py`.
2. Create `agents/my_agent.py` with a `create_my_agent(context)` factory.
3. Add its name to `AgentName`, to `ORDER` in `planning.py`, to `STEPS`, `TASKS` and `managed_agents` in `orchestrator.py`, and describe it in `ORCHESTRATOR_PROMPT`.

### Scoring with missing data

Google Shopping rarely provides battery life, warranty or shipping. A criterion no offer provides is ignored. If only some offers lack it, they get a neutral 50/100 for it. The UI shows "not provided".

What the user says in a message wins over saved preferences, which win over the defaults. A criterion the user stresses ("cheap", "long battery life") counts double before normalization.

### Cost and privacy

- One search uses one SerpApi request; opening the details of a product uses one more, once per session.
- A conversation message costs up to 3 model calls (a few more when an answer is invalid), a search from Discover 1. They are billed by the provider you configure, which receives your messages, saved notes and search results. Claude Opus 5.6 requires 30-day data retention. Search terms are sent to SerpApi.
- Favorites, history and preferences stay in `data/smartbuy.db`. The app has a single local profile: do not host it for several users as is. **Preferences > Memory** erases everything.

### Interface

- Green marks actions, violet marks what the AI produced (score, explanation), amber marks ratings.
- A filter wins over the text of the search, which wins over saved preferences.
- Sorting only changes the display order: ranks and scores stay those of the agents. Scores compare products of the same search only.
- The grid shows 3 columns on desktop, 2 on tablet and 1 on phones.
- Pages live in `ui/views/`, not `ui/pages/`: Streamlit would load a `pages/` folder on its own and bypass the navigation bar.

### Translation (i18n)

All texts are in `config/translations.py`. Arabic switches the layout to right-to-left. To add a language, add it to `LANGUAGES` and to each entry of `T`.
