# SmartBuy AI

A personal shopping assistant you talk to: it asks what matters, searches live offers, shows them with images, refines on request and remembers your favorites. It compares Google Shopping offers from different retailers using a **Goal-Based Agent** (penalty scoring), a **Rule-Based Agent** (eligibility filter), and a **Utility-Based Agent** (scoring & ranking) — inspired by the Goal & Utility-Based decision-making pattern.

## Project Structure

```
smartbuy-ai/
├── app.py                          # CLI entry point
├── config/
│   ├── scoring_weights.py          # Default & per-category weights
│   └── settings.py                 # Global settings
├── models/
│   ├── customer_request.py         # Pydantic: query → structured criteria
│   └── product.py                  # Pydantic: Product → Normalized → Scored
├── agents/
│   ├── shopping_assistant.py       # Conversation: Claude + tools, keyword fallback
│   ├── product_research_agent.py   # On-demand specs, reviews and other sellers
│   ├── request_analyzer.py         # Step 1: NL query parsing (Claude + regex fallback)
│   ├── rule_based_agent.py         # Step 4: hard-constraint filter
│   ├── goal_based_agent.py         # Step 5: penalty-based goal scoring
│   ├── utility_agent.py            # Step 6: utility scoring & ranking
│   └── recommendation_agent.py     # Step 7: explained results
├── tools/
│   ├── serpapi_google_shopping.py  # Live Google Shopping via SerpApi
│   ├── llm_client.py               # Claude client (official Anthropic SDK)
│   ├── memory_store.py             # Favorites, history, preferences (SQLite)
│   └── product_normalizer.py       # Step 3: normalization & dedup
├── graph/
│   └── shopping_workflow.py        # Pipeline orchestration
├── tests/
│   ├── test_rules.py               # Rule-Based Agent tests
│   ├── test_goal_agent.py          # Goal-Based Agent tests
│   ├── test_scoring.py             # Utility-Based Agent tests
│   ├── test_ui_pages.py            # Interface tests (all pages, 4 languages)
│   └── test_normalizer.py          # Normalizer tests
├── .streamlit/config.toml          # Theme: colors, font, corners
├── ui/                             # Presentation only, no scoring logic
│   ├── streamlit_app.py            # Entry point: navigation and page frame
│   ├── layout.py                   # Session, navigation, language, titles, empty states, footer
│   ├── search.py                   # Search form, filters and sorting
│   ├── components.py               # Product cards, score, details, comparison table
│   ├── explanations.py             # "Why this product?" from the agents' scores
│   ├── styles.css                  # Design system and responsive rules
│   ├── translations.py             # i18n: FR, EN, AR, DE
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
#   ANTHROPIC_API_KEY — optional, enables the conversational assistant (https://platform.claude.com)
#   ANTHROPIC_MODEL   — optional, defaults to claude-opus-5-6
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

## Pipeline

```
User Query
    │
    ▼
1. Request Analyzer (LLM or regex) → structured criteria
    │
    ▼
2. Product Search (SerpApi Google Shopping) → raw offers
    │
    ▼
3. Normalizer → clean, deduplicated products
    │
    ▼
4. Rule-Based Agent → hard-constraint eligibility filter
    │
    ▼
5. Goal-Based Agent → penalty scoring (budget, RAM, storage)
    │
    ▼
6. Utility-Based Agent → multi-criteria weighted ranking
    │
    ▼
7. Recommendation Agent → explained results
```

### Agent details

| Agent | Type | Role |
|-------|------|------|
| **Rule-Based Agent** | Deterministic | Binary pass/fail filter on hard constraints (budget, RAM, storage, condition, delivery country) |
| **Goal-Based Agent** | Goal-based | Computes penalty scores proportional to how far a product deviates from each goal. Products that meet all goals score 100/100; violations reduce the score. Uses a configurable `penalty_factor` (default 0.5). |
| **Utility-Based Agent** | Utility-based | Ranks eligible products by weighted multi-criteria scoring: price, performance, reviews, battery, warranty. Weights are adjustable per category and user preference. |

### Conversation

`ShoppingAssistant` runs a tool loop with Claude: `search_products` (the pipeline above), `ask_clarification`, `get_product_details`, `compare_products`, `save_favorite` and `remember_preference`. Claude leads the dialogue; prices, eligibility and scores always come from the agents above. The loop is limited to 6 turns per message, and a request declined by a safety classifier is retried on another Claude model.

Without `ANTHROPIC_API_KEY`, or if Claude fails, a keyword mode handles searches, follow-ups, comparison and details. Search always needs a SerpApi key and an internet connection.

### Scoring with missing data

Google Shopping rarely provides battery life, warranty or shipping. A criterion no offer provides is ignored. If only some offers lack it, they get a neutral 50/100 for it. The UI shows "not provided".

What the user says in a message wins over saved preferences, which win over the defaults. A criterion the user stresses ("cheap", "long battery life") counts double before normalization.

### Cost and privacy

- One search uses one SerpApi request; opening the details of a product uses one more, once per session.
- Claude usage is billed to your Anthropic account. Messages, saved notes and search results are sent to Anthropic, and Claude Opus 5.6 requires 30-day data retention. Search terms are sent to SerpApi.
- Favorites, history and preferences stay in `data/smartbuy.db`. The app has a single local profile: do not host it for several users as is. **Preferences > Memory** erases everything.

### Interface

- Green marks actions, violet marks what the AI produced (score, explanation), amber marks ratings.
- A filter wins over the text of the search, which wins over saved preferences.
- Sorting only changes the display order: ranks and scores stay those of the agents. Scores compare products of the same search only.
- The grid shows 3 columns on desktop, 2 on tablet and 1 on phones.
- Pages live in `ui/views/`, not `ui/pages/`: Streamlit would load a `pages/` folder on its own and bypass the navigation bar.

### Translation (i18n)

All texts are in `ui/translations.py`. Arabic switches the layout to right-to-left. To add a language, add it to `LANGUAGES` and to each entry of `T`.
