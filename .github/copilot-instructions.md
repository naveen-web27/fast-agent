# RightConnect project context

- This repo is RightConnect: FastAPI + async SQLAlchemy/PostgreSQL backend, and a static vanilla-JS frontend in `frontend/`. RightOffers (local shop offers) is the main live product.
- Before changing a feature, check its local owner: `backend/app/features/<feature>/`, then the corresponding page or `frontend/assets/workspace.js`.
- Deployment setup, environment variables, regions, auth providers, and release checks: [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md). Product behavior/status: [PRODUCT.md](../PRODUCT.md), [docs/RIGHTOFFERS_FEATURES.md](../docs/RIGHTOFFERS_FEATURES.md) and [docs/features/](../docs/features/). WhatsApp/Meta setup and known errors: [docs/WHATSAPP_SETUP.md](../docs/WHATSAPP_SETUP.md) (check its Troubleshooting table first).
- Python is pinned to 3.12.8. Local backend commands are in [backend/README.md](../backend/README.md).
- Database bootstrap for a fresh Supabase project: run `db/schema.sql` once; it includes current schema and RLS. It is generated: put every migration's change into the matching `db/schema/NN_area.sql` too, then run `python3 db/scripts/build_schema.py` (checked by `backend/tests/test_schema_files.py`). Do not run `db/seed.sql` in production. For an existing database, apply only migrations newer than its current schema, dev first then prod. Every ORM column change needs a migration before deployment.
- `DB_STATEMENT_CACHE=true` is valid only with Supabase session pooling (port 5432) or a direct connection; leave it false for transaction pooling (port 6543).
- Dev and production are separate Render/Supabase environments. Never copy production secrets into files or messages. Check the active service's `/api/v1/auth/provider-config` and Render/Supabase regions before diagnosing deployment or latency.
- Keep changes focused and preserve the single-file frontend conventions. Do not commit or push unless the user requests it; never expose tokens or credentials in logs or summaries.

## Save tokens: find code by map, not by browsing

Large files — never read them whole; `grep -n` for the function or string, then view a small line range:
`frontend/assets/offers.js` (~4,300 lines), `backend/app/features/offers/service.py` (~2,100), `frontend/pages/offers.html` (~1,100), `docs/features/15-oor-offers.md`.
`offers.js` is split by `// ---------- <section> ----------` markers (helpers, auth, chat assistant, account button, feed, offer viewer, shops, business dashboard, offer form, poster maker, owner analytics, payments, table QR, loyalty, events, start): grep the marker or `function <name>`.

| Symptom / area | Start here |
|---|---|
| Offer feed, filters, deal types, shops, ratings | `backend/app/features/offers/service.py` (`list_offers`, `list_shops`), rules in `offers/rules.py` |
| Owner dashboard, posting offers, packs, payments | `offers/service.py` (`create_offer`, `update_offer`, `_owner_shop`), `offers/payments.py`; UI: `offers.js` "business dashboard", "offer form" |
| Analytics (owner/admin) | `offers/analytics.py` (buffer), `offers/analytics_service.py` (SQL, dashboards) |
| WhatsApp chatbot / website "Ask us" | `offers/bot.py` (parse, replies, signature), `offers/bot_service.py`, `offers/bot_router.py` |
| Weekly offer messages (admin 📣 Marketing) | `offers/marketing*.py`, `backend/admin/offers.html` |
| Login, tokens, WhatsApp codes | `backend/app/features/auth/server_tokens.py`, `auth/login_service.py`, `auth/whatsapp.py`, `backend/app/security/dependencies.py`; browser: `frontend/assets/rc-auth.js`, `wa-signin.js` |
| 429 / rate limits, blocked requests | `backend/app/core/protection.py` |
| Settings / env vars | `backend/app/core/config.py` + env table in `docs/DEPLOYMENT.md` |
| Error → HTTP status | `ERROR_STATUS` in `offers/router.py` (service raises `NotFoundError`, `ConflictError`, `PaymentNeededError`, …) |
| Hourly cleanup, stats flush | `offers/maintenance.py` |
| Admin consoles | `backend/admin/*.html` (served at `ADMIN_PATH`) |

## Build and test (run only what covers the change)

- Build features first and run only the changed feature's tests; run the full suites once before a release/deploy, not after every change.
- Backend unit tests (standard library, no DB needed): `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_offer*.py'` (offers, analytics, bot, marketing); `-p 'test_whatsapp_signin.py'` for login; `-p 'test_protection.py'` for rate limits.
- Schema after a migration: `python3 db/scripts/build_schema.py` then `python3 db/scripts/build_schema.py --check`.
- Syntax: `python3 -m py_compile <file>`; `node --check frontend/assets/offers.js` (or any `.js`); JavaScript inside an `.html` page: save its `<script>` body to a temp `.js` file and `node --check` it (macOS alternative: `osascript -l JavaScript`).
- One browser test file: `cd e2e/node && npx playwright test tests/customer/<name>.spec.js --project=desktop` (add `PW_CHANNEL=chrome` to use installed Chrome). Tests use the mock API, no server needed.
- `py_compile`/imports rewrite the `__pycache__/*.pyc` files that are tracked in git: restore with `git checkout -- '*.pyc'` and delete new ones; never include them in a commit.
