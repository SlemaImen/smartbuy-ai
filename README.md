# SmartBuy AI

Intelligent online shopping assistant that compares Google Shopping offers from different retailers using a **Goal-Based Agent** (penalty scoring), a **Rule-Based Agent** (eligibility filter), and a **Utility-Based Agent** (scoring & ranking) — inspired by the Goal & Utility-Based decision-making pattern.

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
│   ├── request_analyzer.py         # Step 1: NL query parsing (LLM + regex fallback)
│   ├── rule_based_agent.py         # Step 4: hard-constraint filter
│   ├── goal_based_agent.py         # Step 5: penalty-based goal scoring
│   ├── utility_agent.py            # Step 6: utility scoring & ranking
│   └── recommendation_agent.py     # Step 7: LLM-powered explanations
├── tools/
│   ├── serpapi_google_shopping.py  # Live Google Shopping via SerpApi
│   ├── llm_client.py               # OpenAI-compatible LLM client
│   └── product_normalizer.py       # Step 3: normalization & dedup
├── graph/
│   └── shopping_workflow.py        # Pipeline orchestration
├── tests/
│   ├── test_rules.py               # Rule-Based Agent tests
│   ├── test_goal_agent.py          # Goal-Based Agent tests
│   ├── test_scoring.py             # Utility-Based Agent tests
│   └── test_normalizer.py          # Normalizer tests
├── ui/
│   ├── streamlit_app.py            # Dashboard / home page
│   ├── translations.py             # i18n: FR, EN, AR, DE translations
│   └── pages/
│       ├── 1_Assistant_AI.py       # AI search assistant (chat, pagination, charts)
│       ├── 2_Comparaison.py        # Side-by-side product comparison
│       └── 3_Preferences.py        # Scoring weights & delivery preferences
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
#   OPENAI_API_KEY    — optional, enables LLM-powered request analysis & recommendations
#   MODEL_ID          — optional, defaults to gpt-4o-mini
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
2. Type a product query in natural language (French or English), for example:
   > *Je cherche un ordinateur portable neuf pour programmer, avec au moins 16 Go de RAM, un SSD de 512 Go minimum, une bonne autonomie et un budget maximal de 1 000 €. Livraison en Belgique.*
3. Click **Search** — the app queries Google Shopping, filters, scores, and ranks results
4. Review the comparison table, utility chart, goal compliance table, and detailed product cards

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
7. Recommendation Agent (LLM or template) → explained results
```

### Agent details

| Agent | Type | Role |
|-------|------|------|
| **Rule-Based Agent** | Deterministic | Binary pass/fail filter on hard constraints (budget, RAM, storage, condition, delivery country) |
| **Goal-Based Agent** | Goal-based | Computes penalty scores proportional to how far a product deviates from each goal. Products that meet all goals score 100/100; violations reduce the score. Uses a configurable `penalty_factor` (default 0.5). |
| **Utility-Based Agent** | Utility-based | Ranks eligible products by weighted multi-criteria scoring: price, performance, reviews, battery, warranty. Weights are adjustable per category and user preference. |

### LLM integration

When `OPENAI_API_KEY` is set in `.env`, the pipeline uses an LLM (OpenAI-compatible API) for:
- **Request analysis** — smarter extraction of budget, specs, use case, and automatic priority weight adjustment
- **Recommendations** — natural language explanations per product (why it ranked there, goal compliance, who it suits)

Without an API key, everything falls back to deterministic regex/template logic — the app works fully offline.

## Multi-Page UI

The Streamlit interface is split into four pages:

| Page | Description |
|------|-------------|
| **Dashboard** (`streamlit_app.py`) | Home page with hero banner, feature overview, recent searches, and how-it-works summary |
| **Assistant AI** (`pages/1_Assistant_AI.py`) | Conversational search: chat bubbles, progress bar, paginated product cards with score bars, 4 tabs (Recommendations, Comparison table, Charts, Rejected) |
| **Comparaison** (`pages/2_Comparaison.py`) | Side-by-side product comparison with metrics, score breakdown, goal compliance, and trade-off summary |
| **Preferences** (`pages/3_Preferences.py`) | Adjustable scoring weights (price, performance, reviews, battery, warranty), delivery country, and currency |

### Translation (i18n)

The UI supports **4 languages**: French, English, Arabic, and German. A language selector appears in the sidebar of every page. Switching language translates all labels, buttons, placeholders, progress messages, and tab titles instantly.

Arabic triggers automatic **right-to-left (RTL)** layout via injected CSS.

All translations are centralized in `ui/translations.py` (~120 keys). To add a language, add a new column to the `T` dictionary and register the display name in `LANGUAGES`.

### Pagination

Product results in the Assistant page are paginated. The user can choose 3, 5, 10, or 20 items per page via a sidebar slider. Navigation buttons (first, previous, next, last) appear above and below the product cards.

### Responsive Design

Pages use CSS `clamp()` for font sizes, flexible grid columns, and media queries for screens under 768px.
