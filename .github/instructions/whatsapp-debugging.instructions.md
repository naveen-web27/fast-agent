---
description: "Use when debugging WhatsApp problems: chatbot not replying, webhook 401/403, login code not arriving, template errors 132001/141010, Meta token or permission errors, marketing messages."
---
# WhatsApp debugging (RightOffers number +91 63747 09647)

1. Read the **Troubleshooting** table in `docs/WHATSAPP_SETUP.md` first — most problems are Meta settings, not code.
2. Ask for the exact Render log lines from the minute of the test. Key lines:
   - `POST /api/v1/whatsapp/webhook … 200` + `WhatsApp webhook: N customer message(s)` → message arrived.
   - `Rejected WhatsApp webhook: bad signature` → `WHATSAPP_APP_SECRET`.
   - `WhatsApp webhook for phone_number_id … ignored` → `WHATSAPP_PHONE_NUMBER_ID`.
   - `WhatsApp Cloud API refused a … message (status, code N)` → Meta's error code (100 = token permissions, 131047/131026 = recipient, 132001 = template name/language).
   - `WhatsApp sign-in setting problem: …` → a Render value is in the wrong format.
3. Safe server checks without secrets: unsigned `POST /api/v1/whatsapp/webhook` → 401 = bot on, 404 = off; `GET /api/v1/auth/provider-config` → `whatsapp_signin`.
4. Code: `backend/app/features/offers/bot*.py` (chatbot), `backend/app/features/auth/whatsapp.py` (sending), `auth/login_service.py` + `auth/server_tokens.py` (login codes), `offers/marketing*.py` (offer messages), settings in `backend/app/core/config.py`.
5. Never ask for or print tokens or the App secret; if one was shown, tell the user to rotate it (steps in `docs/WHATSAPP_SETUP.md`).
