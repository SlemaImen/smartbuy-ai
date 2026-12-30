# ADR 0001: layered architecture under `src/qavyn/`

- Status: accepted
- Date: 2026-12-28

## Context

The code lived in flat folders at the root of the repository: `agents/`, `checkout/`, `config/`, `integrations/`, `models/`, `orchestration/`, `security/`, `services/`, `tools/`, `ui/`, plus `app.py` (command line) and a root `config.py` that nothing used.

Three problems came with that layout:

- The folder names said what a file was technically, not which part of the system it belonged to. `services/` mixed scoring engines, search, cart totals, the public demo and text templates; `tools/` mixed the agents' tools with the SQLite stores, the language model client and the SerpApi connector.
- `orchestration/graph.py` held the state, the routing, the nodes and the assembly of the graph in one file.
- Nothing was installable: the app only worked when started from the root, and the tests relied on that.

## Decision

Move the code into one installable package, `qavyn`, under `src/`, split into layers:

| Layer | Holds |
|---|---|
| `presentation/` | `streamlit/` (app, layout, navigation, components, views, assets) |
| `application/` | `use_cases/`, `services/`, `workflows/`, `dto/` |
| `domain/` | `entities/`, `value_objects/`, `engines/`, `services/`, `policies/` |
| `ai/` | `orchestration/`, `agents/`, `tools/`, `prompts/` |
| `infrastructure/` | `external/` (`serpapi/`, `shopify/`, `llm/`, `merchants/`), `persistence/` (`sqlite/`, `repositories/`), `demo.py` |
| `security/` | authorization, spending limits, audit |
| `config/` | settings, ranking weights, brands, shops, translations, logging |

The intended dependency direction is `presentation -> application -> domain`, with `ai` and `infrastructure` plugging in and `domain` importing from no other layer.

Along with the move:

- `pyproject.toml` declares the package, the `qavyn` command (`qavyn.main:main`) and the pytest settings. Installation is `pip install -r requirements.txt` then `pip install -e .`.
- `orchestration/graph.py` was split into `ai/orchestration/state.py`, `routing.py`, `nodes.py`, `graph.py` and `checkpoints.py`. `run_agent()`, `FACTORIES` and `TASKS` are in `nodes.py`.
- `ui/layout.py` was split into `layout.py` and `navigation.py`. The page files were renamed from numbered French names to English names (`assistant.py`, `discover.py`, `comparison.py`, ...).
- The tests were sorted into `tests/unit`, `integration`, `workflow`, `security` and `e2e`.
- The root `config.py` was deleted. `config/logging.py` was added. `migrations/` and `scripts/` were created empty.

## Consequences

### What this was, and was not

This was a move of files into layers, not a rewrite. Classes and functions kept their names and their code; only the import lines and a few file names changed. The behavior of the app is the same and all tests pass. The layering is therefore a map of where things should live, not yet a rule the code obeys.

### Known debt: dependencies that cross layers the wrong way

Found by searching the import lines on 2026-12-28.

`domain` importing from another layer (it should import from none):

| File | Imports |
|---|---|
| `domain/services/comparison_service.py` | `qavyn.application.dto.agent_result` (`ComparisonReport`, `Highlights`, `ProductVerdict`) |
| `domain/services/price_service.py` | `qavyn.application.dto.agent_result` (`PriceAnalysis`) |
| `domain/services/trust_service.py` | `qavyn.application.dto.agent_result` (`TrustAssessment`, `TrustSignal`) |
| `domain/policies/purchase_policy.py` | `qavyn.security.spending_limits` (`COUNTED`, `SpendingLimits`, `committed`) |

No `domain` module imports from `qavyn.infrastructure`, `qavyn.ai` or `qavyn.presentation`. The first three rows have the same cause: the result types of the comparison, price and trust services were defined in the agents' contract file and moved with it to `application/dto/`.

`application` importing from `ai` (the orchestrator is started from the application layer):

| File | Imports |
|---|---|
| `application/services/shopping_service.py` | `qavyn.ai.orchestration.orchestrator` (`Orchestrator`, `Unfinished`) |
| `application/workflows/shopping_workflow.py` | `qavyn.ai.orchestration.orchestrator` (`Orchestrator`) |
| `application/workflows/shopping_workflow.py` | `qavyn.ai.orchestration.planning` (`SEARCH_CHAIN`) |
| `application/workflows/purchase_workflow.py` | `qavyn.ai.orchestration.orchestrator` (`PURCHASE_THREAD`, `Orchestrator`, `Unfinished`) |

Since `ai/tools/` and `ai/agents/` import `application/`, these two layers depend on each other. No `application` module imports from `qavyn.presentation`.

`application` importing concrete `infrastructure` classes instead of interfaces (`domain/repositories/` is still a placeholder):

| File | Imports |
|---|---|
| `application/services/shopping_service.py` | `infrastructure.persistence.repositories.memory_store` |
| `application/workflows/shopping_workflow.py` | `infrastructure.persistence.repositories.memory_store` |
| `application/workflows/purchase_workflow.py` | `infrastructure.persistence.repositories.memory_store`, `purchase_store` |
| `application/use_cases/search_products.py` | `infrastructure.external.serpapi.google_shopping`, `infrastructure.external.shopify.shopify_client` |
| `application/use_cases/research_product.py` | `infrastructure.external.serpapi.google_shopping` |
| `application/use_cases/purchase_products.py` | `infrastructure.demo`, `infrastructure.external.merchants` (base, redirect, sandbox, shopify adapters), `infrastructure.external.shopify.shopify_client`, `infrastructure.persistence.repositories.purchase_store` |
| `application/use_cases/manage_orders.py` | `infrastructure.external.merchants.base_adapter`, `infrastructure.persistence.repositories.purchase_store` |

Other crossings:

- `security/audit.py` and `security/authorization.py` import `PurchaseStore` from `infrastructure/persistence/`.
- Ten presentation modules import `infrastructure/` directly, mostly the two stores and `demo`: `layout.py`, `navigation.py`, `components/agent_view.py` (also the language model client), `components/products.py`, and the views `assistant.py`, `cart.py`, `dashboard.py`, `insights.py`, `orders.py`, `preferences.py`. Several also import `domain/` and `security/spending_limits`.

`infrastructure`, `security` and `config` import nothing from `application`, `ai` or `presentation`, and `ai` imports nothing from `presentation`.

None of this is checked automatically: there is no import linter in the project.

### Placeholder packages

These packages contain only an `__init__.py` with a docstring that says "Planned". They are not features:

- `presentation/api/`, `presentation/api/routes/`, `presentation/api/schemas/`
- `domain/repositories/`
- `ai/memory/`, `ai/guardrails/`
- `infrastructure/persistence/postgres/`, `infrastructure/cache/`, `infrastructure/messaging/`, `infrastructure/monitoring/`
- `tests/contract/`

They show where the code is meant to go. The risk is that a reader takes them for something that works; the documentation must keep calling them planned until they hold code. `migrations/` and `scripts/` are empty for the same reason.

### `views`, not `pages`

The Streamlit page files are in `presentation/streamlit/views/`. A layout that follows Streamlit's habits would call this folder `pages`, but Streamlit bypasses the router on direct links when a `pages` folder sits next to the app. The name `views` must be kept.

### Practical effects

- The package must be installed (`pip install -e .`) for the `qavyn` command and `python -m qavyn.main`. `streamlit run src/qavyn/presentation/streamlit/app.py` also works without installation, because `app.py` adds `src/` to the path.
- Streamlit Community Cloud deployments must change their main file path to `src/qavyn/presentation/streamlit/app.py`.
- Import paths are longer, and every import of the old flat modules is gone: outside code or notes that used them must be updated.
- The data files keep their names and place (`data/`), so existing local data is still read.
