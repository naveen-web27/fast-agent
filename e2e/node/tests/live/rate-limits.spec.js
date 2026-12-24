// LIVE (opt-in): rate limits really trigger. Sends bursts, so your IP may be blocked for up to 15 minutes afterwards.
// Never runs against production. Run: E2E_RATE_LIMIT_TESTS=1 LIVE_BASE_URL=http://127.0.0.1:8000 npx playwright test tests/live/rate-limits.spec.js
const { test, expect } = require('@playwright/test');
const { isProduction, rateLimitTests } = require('../../support/env');

test.describe.configure({ mode: 'serial' });

test.describe('Live · rate limits (opt-in)', () => {
  test.skip(!rateLimitTests, 'set E2E_RATE_LIMIT_TESTS=1 to run');
  test.skip(isProduction, 'never burst-test production: it would block real customers sharing your IP');

  test('offer event counters stop at 60 a minute per IP with Retry-After', async ({ request }) => {
    let limited = null;
    for (let i = 0; i < 70 && !limited; i += 1) {
      // An invalid body is enough: limits are checked before validation, and nothing is written.
      const response = await request.post('/api/v1/offers/events', { data: {} });
      if (response.status() === 429) limited = response;
      else expect(response.status()).toBe(422);
    }
    expect(limited, 'no 429 after 70 requests').not.toBeNull();
    expect(Number(limited.headers()['retry-after'])).toBeGreaterThan(0);
    expect(await limited.json()).toEqual({ detail: 'Too many requests. Please slow down and try again shortly.' });
  });

  test('API calls without a User-Agent are refused', async ({ playwright, baseURL }) => {
    const bare = await playwright.request.newContext({ baseURL, userAgent: '' , extraHTTPHeaders: { 'User-Agent': '' } });
    const response = await bare.get('/api/v1/offers/config');
    expect(response.status()).toBe(403);
    await bare.dispose();
  });
});
