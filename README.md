# SmartBuy AI

Intelligent online shopping assistant that compares Google Shopping offers from different retailers using a **Rule-Based Agent** (eligibility filter) and a **Utility-Based Agent** (scoring & ranking).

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
│   ├── request_analyzer.py         # Step 1: NL query parsing
│   ├── rule_based_agent.py         # Step 4: hard-constraint filter
│   ├── utility_agent.py            # Step 5: utility scoring & ranking
│   └── recommendation_agent.py     # Step 6: explanation generation
├── tools/
│   ├── serpapi_google_shopping.py  # Live Google Shopping via SerpApi
│   └── product_normalizer.py       # Step 3: normalization & dedup
├── graph/
│   └── shopping_workflow.py        # Pipeline orchestration
├── tests/
│   ├── test_rules.py               # Rule-Based Agent tests
│   ├── test_scoring.py             # Utility-Based Agent tests
│   └── test_normalizer.py          # Normalizer tests
├── ui/
│   └── streamlit_app.py            # Streamlit MVP interface
└── requirements.txt
```

## Quick Start

```bash
pip install -r requirements.txt

# CLI mode
python app.py "laptop neuf, 16 Go RAM, SSD 512 Go, budget 1000€, livraison Belgique"

# Streamlit UI
streamlit run ui/streamlit_app.py

# Run tests
pytest tests/ -v
```

## Live Google Shopping (SerpApi)

Copy `.env.example` to `.env` and add your SerpApi API key from https://serpapi.com/manage-api-key to `.env` only. Do not put keys in `.env.example`:

```powershell
Copy-Item .env.example .env
# Edit .env and set SERPAPI_API_KEY to your own key
streamlit run ui/streamlit_app.py
```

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

1. **Request Analyzer** — extracts category, budget, constraints, preferences
2. **Product Search** — searches online offers with SerpApi Google Shopping
3. **Normalizer** — unifies fields, currencies, deduplicates
4. **Rule-Based Agent** — rejects products that fail hard constraints
5. **Utility-Based Agent** — scores and ranks eligible products
6. **Recommendation Agent** — explains rankings, trade-offs, missing data
