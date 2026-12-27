# RightOffers end-to-end tests

Playwright tests for RightOffers (`frontend/pages/offers.html` and the `/api/v1/offers` API), written twice with the
same structure: **Node.js** (`node/`) and **Python** (`python/`). Each file tests **one functionality**, and files
are grouped by **who uses it**:

```
e2e/
├── shared/                     used by both languages
│   ├── fixtures.json           mock shops, offers, videos, users (customer / owner / admin)
│   └── supabase-stub.js        fake Google sign-in: the test chooses who is signed in
├── node/                       Playwright Test (JavaScript)
│   ├── playwright.config.js    projects: desktop, mobile (Pixel 7), live
│   ├── support/                mock-api.js · fixtures.js · static-server.js · env.js
│   └── tests/
│       ├── customer/           browse-offers · search-and-filter · offer-viewer · like-offer · report-offer ·
│       │                       share-offer · shops-directory · shop-page · offer-videos · table-qr-review ·
│       │                       loyalty-cards · location · info-pages · sign-in-out · safe-rendering
│       ├── shop-owner/         sign-in-gate · dashboard · add-shop · edit-shop · today-status · poster-maker
│       ├── admin/              admin-panel · search-shops · add-shop-for-owner · grant-pack
│       └── live/               pages · public-api · auth-required · input-validation · security-headers · rate-limits
├── python/                     pytest + pytest-playwright (same tests, same names with test_ and _)
│   ├── conftest.py             fixtures: offers, api, role/place markers, live_api
│   ├── support/                mock_api.py · pages.py · env.py · check_mock_parity.py
│   └── tests/{customer,shop_owner,admin,live}/
└── load/load-test.mjs          capacity test (no dependencies)
```

## Two kinds of tests

| Kind | Folders | Server | What it proves |
|---|---|---|---|
| **Role UI tests** | `customer/`, `shop-owner/`, `admin/` | None. The static `frontend/` is served locally and every `/api/v1` call is answered by the mock API for the chosen role | Every page and button works for each role. Fast and offline, never touches real data |
| **Live checks** | `live/` | A real running server at `LIVE_BASE_URL` (local, dev or production) | The real API answers. Sign-in is enforced, bad input gets a 4xx, bodies over 1 MB get 413, plus security headers, CORS, no API docs and no secret files. **Read-only** |

Role UI tests also fail on any uncaught JavaScript error, and on any API call the mock does not know (so a new endpoint
can't slip through untested).

## Run the Node tests

```bash
cd e2e/node
npm install
npx playwright install chromium          # or: export PW_CHANNEL=chrome to use installed Google Chrome
npm test                                 # customer + shop owner + admin, on desktop and mobile
npm run test:customer                    # one role (also test:owner, test:admin)
npx playwright test tests/customer/like-offer.spec.js     # one functionality
LIVE_BASE_URL=http://127.0.0.1:8000 npm run test:live    # live checks (start the API first)
npm run report                           # HTML report with screenshots and traces of failures
```

### Against the dev server (https://whatsapp-agent-x3u6.onrender.com)

Dev sleeps when idle; the tests wake it first (up to 2 minutes).

macOS / Linux:

```bash
cd e2e/node
LIVE_BASE_URL=https://whatsapp-agent-x3u6.onrender.com npx playwright test --project=live --workers=1
LIVE_BASE_URL=https://whatsapp-agent-x3u6.onrender.com npx playwright test tests/live/public-api.spec.js --project=live
E2E_RATE_LIMIT_TESTS=1 LIVE_BASE_URL=https://whatsapp-agent-x3u6.onrender.com npx playwright test tests/live/rate-limits.spec.js --project=live --workers=1
```

Windows PowerShell:

```powershell
cd e2e\node
$env:LIVE_BASE_URL = "https://whatsapp-agent-x3u6.onrender.com"
npx playwright test --project=live --workers=1
```

Rate-limit tests need a normal internet connection: behind a corporate proxy/VPN (e.g. Zscaler) requests leave through
several public IPs, each with its own limit, so the 429 never comes. Afterwards your IP may be limited on dev for a
few minutes.

## Run the Python tests

```bash
cd e2e/python
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium   # or add: --browser-channel chrome
python3 -m pytest                        # all role UI tests (live tests skip without LIVE_BASE_URL)
python3 -m pytest tests/shop_owner       # one role
python3 -m pytest tests/admin/test_grant_pack.py           # one functionality
python3 -m pytest --device "Pixel 7"     # as a phone
LIVE_BASE_URL=http://127.0.0.1:8000 python3 -m pytest tests/live
python3 support/check_mock_parity.py     # the Python and Node mock APIs still agree (needs node)
```

## Settings (environment variables)

| Variable | Default | Use |
|---|---|---|
| `LIVE_BASE_URL` | unset (live tests skipped) | Server for `live/` tests, e.g. `http://127.0.0.1:8000`, the dev onrender URL, or `https://rightconnect.app` |
| `LIVE_OFFERS_DOMAIN_URL` | unset | e.g. `https://rightoffers.in/`: checks the RightOffers domain opens the offers page |
| `E2E_RATE_LIMIT_TESTS` | off | `1` runs `live/rate-limits` (bursts until 429). **Refused for production hosts**: your IP can be blocked for 15 minutes |
| `PW_CHANNEL` (Node) | Playwright Chromium | `chrome` uses the installed Google Chrome |
| `E2E_STATIC_PORT` / `E2E_STATIC_PORT_PY` | 4173 / 4174 | Port of the local static frontend |

Live tests against production only read, apart from requests the server must reject (no token, invalid input).
Run them with one worker (`npm run test:live` already does) so they stay far below the per-IP limits.

## Add a test

1. Pick the role folder, then add **one file per functionality**: `node/tests/<role>/<feature>.spec.js` and
   `python/tests/<role>/test_<feature>.py`.
2. Choose who is signed in: Node `test.use({ role: 'owner' })`; Python `@pytest.mark.role("owner")`
   (`visitor` is the default, also `customer` and `admin`). A saved town: `test.use({ place: {...} })` /
   `@pytest.mark.place({...})`.
3. Change data for one test through `api` (for example `api.offers[0].title = '...'`), or replace one response with
   `api.override('GET', '/offers/shops', () => ({ status: 500, json: {...} }))` (Python returns `Result(500, {...})`).
4. Check what the page sent with `api.calls('POST', '/offers/events')` (each call has `body`, `query` and `role`).
5. New endpoint? Add it to **both** `node/support/mock-api.js` and `python/support/mock_api.py`, add a line to
   `SCENARIO` in `check_mock_parity.py`, and add a `live/` check if it is public or must require sign-in.

## Load test (how much traffic)

```bash
TARGET=https://your-staging.onrender.com STEPS=5,10,25,50 DURATION=20 node e2e/load/load-test.mjs
```

Each virtual visitor opens the offers page the way a browser does. The script prints requests/s, page opens/s,
p50/p95/p99 latency, 429s and 5xx per step. One machine is one IP, so the server's per-IP limit (300 API calls/min)
answers 429 almost at once. For real capacity numbers, test a **staging copy with `RATE_LIMITS_ENABLED=false`**,
never production (the script refuses production hosts unless `LOAD_ALLOW_PRODUCTION=1`).

## CI

```yaml
- run: cd e2e/node && npm install && npx playwright install --with-deps chromium && npx playwright test
- run: cd e2e/python && pip install -r requirements.txt && python -m playwright install chromium && pytest && python support/check_mock_parity.py
```
