---
description: "Use when editing the RightOffers web page or its scripts: offers.js, offers.html, rc-auth.js, wa-signin.js, admin offers console, or the Playwright e2e tests and mock API."
applyTo: "frontend/assets/offers.js, frontend/pages/offers.html, frontend/assets/rc-auth.js, frontend/assets/wa-signin.js, backend/admin/offers.html, e2e/**"
---
# RightOffers frontend (`frontend/pages/offers.html` + `frontend/assets/offers.js`)

- `offers.html` holds all CSS and markup; `offers.js` is one IIFE (~4,300 lines). Find code with `grep -n "// ---------- "` (section markers) or `grep -n "function <name>"`; view only that range.
- Key helpers at the top of `offers.js`: `STRINGS.en` + `t('key', vars)` (all visible text goes in `STRINGS.en`), `esc()` (escape **every** dynamic value in HTML), `safeUrl()` (every URL in `src`/`href`), `api(path, {method, body, auth})`, `state`, `openSheet()`, `toast()`.
- Clicks are handled by one delegated listener near the end (`document.addEventListener('click'` under "events"): add `data-*` attributes and a branch there instead of new listeners per element.
- Sign-in: `rc-auth.js` wraps `supabase.createClient` so pages see WhatsApp (own server) and Google (Supabase) sessions the same way; `wa-signin.js` is the WhatsApp code dialog.
- After changing `offers.js`, `rc-auth.js` or `wa-signin.js`, bump its `?v=YYYYMMDD` in `offers.html` so browsers and the app fetch the new file.
- Check syntax: `node --check frontend/assets/offers.js`.

## E2E tests (`e2e/`)

- Node (Playwright) and Python (pytest-playwright) suites mirror each other: one file per functionality under `tests/<role>/`. Both use a mock API (`e2e/node/support/mock-api.js`, `e2e/python/support/mock_api.py`) fed by `e2e/shared/fixtures.json`; any API call the mock does not know fails the test.
- Change a response shape → update both mocks and `fixtures.json`, then `cd e2e/python && python3 support/check_mock_parity.py`.
- Run one file: `cd e2e/node && npx playwright test tests/customer/<name>.spec.js --project=desktop` (`PW_CHANNEL=chrome` for installed Chrome). Full suite (`npx playwright test`) only before a release.
- Live read-only checks against a server: `LIVE_BASE_URL=https://<site> npx playwright test --project=live --workers=1`. See `e2e/README.md`.
