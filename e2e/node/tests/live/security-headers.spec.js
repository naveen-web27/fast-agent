// LIVE: browser security headers, no API docs in production, no CORS for strangers, scanner paths hidden.
const { test, expect } = require('@playwright/test');
const { LIVE_BASE_URL } = require('../../support/env');

const local = ['127.0.0.1', 'localhost'].includes(new URL(LIVE_BASE_URL).hostname);

test.describe('Live · security headers and exposure', () => {
  test('API responses forbid caching, sniffing, framing and scripts', async ({ request }) => {
    const headers = (await request.get('/api/v1/offers/config')).headers();
    expect(headers['x-content-type-options']).toBe('nosniff');
    expect(headers['x-frame-options']).toBe('DENY');
    expect(headers['content-security-policy']).toBe("default-src 'none'; frame-ancestors 'none'");
    expect(headers['cache-control']).toBe('no-store');
    expect(headers['referrer-policy']).toBe('strict-origin-when-cross-origin');
    if (LIVE_BASE_URL.startsWith('https://')) expect(headers['strict-transport-security']).toMatch(/max-age=\d+/);
  });

  test('pages cannot be framed (clickjacking) and do not leak the server software', async ({ request }) => {
    const headers = (await request.get('/pages/offers.html')).headers();
    expect(headers['content-security-policy']).toContain("frame-ancestors 'none'");
    expect(headers['x-frame-options']).toBe('DENY');
    expect(headers.server || '').not.toMatch(/uvicorn|python/i);
  });

  test('interactive API docs are off outside local development', async ({ request }) => {
    test.skip(local, 'docs may be enabled locally');
    for (const path of ['/docs', '/redoc', '/openapi.json']) expect((await request.get(path)).status(), path).toBe(404);
  });

  test('other websites cannot read the API from a browser (CORS)', async ({ request }) => {
    const response = await request.get('/api/v1/offers/config', { headers: { Origin: 'https://evil.example' } });
    expect(response.headers()['access-control-allow-origin']).toBeUndefined();
  });

  test('secret files and scanner paths are not served', async ({ request }) => {
    for (const path of ['/.env', '/.git/config', '/backend/.env']) {
      const response = await request.get(path);
      expect(response.status(), path).toBe(404);
      expect(await response.text()).not.toMatch(/DATABASE_URL|RAZORPAY|SUPABASE/);
    }
  });

  test('error responses are short JSON, never stack traces', async ({ request }) => {
    const response = await request.get('/api/v1/offers/o/zzzzzzzz9');
    const text = await response.text();
    expect(text).not.toMatch(/Traceback|sqlalchemy|asyncpg|File "/);
  });

  test('the Razorpay webhook rejects unsigned calls', async ({ request }) => {
    const response = await request.post('/api/v1/payments/webhook', { data: { event: 'order.paid' } });
    expect([400, 401, 403]).toContain(response.status());
  });
});
