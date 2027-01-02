---
description: "Use when editing RightOffers backend code: offers feed, shops, owner dashboard, deal types, ratings, analytics, chatbot, marketing, payments, migrations for offers."
applyTo: "backend/app/features/offers/**"
---
# RightOffers backend (`backend/app/features/offers/`)

| File | Owns | Rule |
|---|---|---|
| `rules.py` | Validation and pure logic: abuse filter, phones/links, images, dates, slots, `PRODUCT_TYPES`, `DEAL_TYPES` + `detect_deal`, `public_rating` | **Standard library only** (tests load it with `importlib`, no FastAPI/SQLAlchemy). Raise `RuleError` → HTTP 422 |
| `schemas.py` | Pydantic models | Define a class above any class that uses it (`test_schema_order.py`). `Strict` = `extra="forbid"` |
| `service.py` | All DB work | Raise `NotFoundError`/`ConflictError`/`PaymentNeededError`/`ForbiddenError`/`MobileNeededError`/`UnavailableError`; `router.py` maps them in `ERROR_STATUS` via `_run()`. Use `NO_IMAGES` options so feed queries never load poster bytes |
| `router.py` | `/api/v1/offers` (public + `/owner/*`) and `admin_router` (`/api/v1/admin/offers`) | Owners get `service.Actor` from `current_actor`; admins `require_platform_admin` |
| `analytics.py` / `analytics_service.py` | In-memory event buffer; batched SQL every ~20 s; owner/admin dashboards | Counter endpoints must never write to the DB per request — add to `analytics.BUFFER` |
| `bot.py` / `bot_service.py` / `bot_router.py` | Chatbot: parsing + replies + Meta signature (stdlib) / DB answers / `POST /offers/bot`, `GET|POST /whatsapp/webhook` | Webhook: check `bot.signature_ok` before reading the body; reply in a background task; dedupe with `whatsapp_inbound` |
| `marketing.py` / `marketing_service.py` / `marketing_router.py` | Weekly offer messages (admin) | Only opted-in, due (6 days) numbers; claim each number (`_claim`) right before sending |
| `payments.py`, `share.py`, `moderation.py`, `maintenance.py` | Razorpay, `/o/ /s/ /m/ /v/` previews, image check, hourly cleanup + stats flush | — |

- New endpoint: add it to both mock APIs (`e2e/node/support/mock-api.js`, `e2e/python/support/mock_api.py`) and a line to `SCENARIO` in `e2e/python/support/check_mock_parity.py`; public endpoints may need a rate rule in `backend/app/core/protection.py`.
- New column/table: migration in `db/migrations/NNN_name.sql` (`IF NOT EXISTS`, safe to run twice, RLS + `REVOKE … FROM anon, authenticated`), the same in `db/schema/50_offers.sql` (or `70_whatsapp_bot.sql`), rebuild `db/schema.sql`, ORM in `backend/app/models/offer.py` / `whatsapp_bot.py`, and the migration list in the agreement test (`test_offers.py` / `test_offer_*.py`).
- Tests: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_offer*.py'`.
- Document behavior changes in `docs/features/15-oor-offers.md` (technical) and `docs/RIGHTOFFERS_FEATURES.md` (plain language) when user-visible.
