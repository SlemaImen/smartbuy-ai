# QAVYN: security

Other documents: [architecture](ARCHITECTURE.md), [agents](AGENTS.md), [data flow](DATA_FLOW.md).

All paths below are relative to `src/qavyn/`.

## 1. Security and authorization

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

Where each protection lives:

| File | Role |
|---|---|
| `security/authorization.py` | Records the person's explicit agreement to one exact purchase. Only the interface calls it, never an agent. |
| `security/spending_limits.py` | Maximum amounts per purchase and per month, set by the person |
| `security/audit.py` | Trace of every purchase step. Only listed fields are kept, so a secret cannot slip in. |
| `domain/policies/purchase_policy.py` | What a purchase must respect, checked when it is prepared and again just before it is made |
| `application/use_cases/purchase_products.py` | `CheckoutManager`: prepare, authorize, execute |
| `infrastructure/external/merchants/payment_service.py` | Simulated payment, safe payment addresses |
| `infrastructure/persistence/repositories/purchase_store.py` | Cart, checkouts, authorizations, orders and audit log (SQLite). Never holds card data. |

None of these files calls a language model.

### Authorization

- A checkout is valid 15 minutes. An authorization is valid 5 minutes and usable once.
- The fingerprint covers products, quantities, prices, shipping, currency, country and postal code. Any change requires a new authorization.
- Only `presentation/streamlit/views/cart.py` records an authorization. A resumed workflow carries its identifier, which the policy checks in the database; a text such as "yes" is refused.
- The planner cannot choose the Checkout agent: it is removed from every plan, whether written by a model or by keywords. The Checkout agent verifies and prepares a purchase; it cannot authorize it.
- In the conversation, "buy number 1" adds the product to the cart. Nothing more.

The steps of a purchase are described in [DATA_FLOW.md](DATA_FLOW.md#4-checkout).

### Spending limits

The limits apply per purchase (500 EUR by default) and per month (1000 EUR by default). They are set in Preferences and checked twice: when the purchase is prepared and again just before it is made.

Redirected and unpaid orders count against the monthly limit until the person says they did not buy. Sandbox orders and Shopify test orders are left out of the spending.

With Shopify, shipping and taxes are added on Shopify's page: the amount paid can exceed the amount checked against the limits, and both are then shown.

### Audit

Each step of a purchase is written to the audit log, which is stored with the orders in the local database. Only an allow-list of fields is kept. The **My orders** page shows the log of each purchase.

### Known limits

The database is a local file without encryption, and the audit log can be erased from Preferences. Each account has its own file, but whoever can read the server's disk can read them all. The postal code is saved locally; it is not sent to sellers.

## 2. Demo mode protections

The demo has no accounts. With `QAVYN_DEMO=1` (`infrastructure/demo.py`):

- each visitor gets a separate, temporary space, lost when the page is reloaded and deleted after about two days;
- only Sandbox purchases are possible, and the Shopify settings are ignored;
- paid requests are limited to 5 per visit and 20 per day for everyone, and a search repeated within an hour is free;
- no language model is called, so visitors cannot spend the owner's credit.

The limits can be changed with `QAVYN_DEMO_VISITOR_LIMIT` and `QAVYN_DEMO_DAILY_LIMIT`; `QAVYN_DEMO_DIR` sets the folder of the visitors' temporary files. Reloading the page starts a new visit, so the daily limit is the real protection. Its counter is a temporary file and can restart with the server: also watch the quota at SerpApi.

The deployment steps are in the [README](../README.md#public-demo).

## 3. Try a purchase without paying

1. Add a product to the cart and open **Cart**.
2. Keep **Sandbox**, enter a postal code and choose the simulated answer: approved, declined or error.
3. Check the summary, tick the box and authorize.
4. Open **My orders**: the order is marked SANDBOX and does not count as spending.

## 4. Future MCP integration

The project does not use MCP. The safeguards to put in place before adding it are listed in the [README](../README.md#security-notes-and-future-mcp-integration).

## 5. Accounts and access

| Risk | Protection |
|---|---|
| Stolen account file | Passwords and one-time codes hashed with Argon2id; cookie tokens stored as SHA-256 of 256 random bits |
| Password guessing | 5 failed logins per address in 15 minutes, counted in the database; 10 characters at least, common ones refused |
| Finding out who has an account | Same answer and same work for a wrong password and an unknown address, and for every recovery request. Registration does say when an address is taken |
| Stolen session | The browser only holds an `HttpOnly`, `SameSite=Lax` cookie (`Secure` over HTTPS). 12 hours, or 30 days if the person asks |
| Forged login from another site | The cookie route needs a header other sites cannot send, and a ticket valid once for 60 seconds |
| Using the app after logout | The session is deleted on the server; its cookie stops working everywhere. Changing the password closes the other sessions |
| Reading someone else's data | One database file per account, chosen from the login session, never from a page, a link or a form |
| Becoming administrator | Registration always creates a user. The role is read from the database at each action; nobody changes their own, and one administrator always remains |
| Code guessing | 8 digits, 15 minutes, 5 tries, usable once |

Checks happen three times: the router sends visitors to the login page and does not declare the administration page to users; each page checks again (`session.require_access`); each administration action checks once more (`UserAdministration`).

| File | Role |
|---|---|
| `application/services/auth_service.py` | Registration, login, codes, passwords |
| `application/use_cases/manage_users.py` | Administration |
| `security/access_control.py` | Roles and permissions |
| `infrastructure/persistence/repositories/account_store.py` | `data/accounts.db`: users, sessions, codes, attempts, settings |
| `infrastructure/persistence/sqlite/database.py` | `data/users/<id>.db`: path of each person's data |
| `presentation/streamlit/session.py`, `server.py` | Streamlit session, cookie |

The tables are created on first use; there is no migration to run. Row Level Security does not apply: the app uses SQLite, and the separation is by file.

Known limits:

- Limits are per address, not per network address: someone can block an address for 15 minutes, or try one password on many accounts. Put a rate limit in the reverse proxy before publishing.
- Serve the app over HTTPS, or passwords travel in clear.
- Without SMTP settings, addresses are not confirmed.
- People cannot delete their account themselves yet; they can erase their shopping data in Settings.
