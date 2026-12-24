// Shared Playwright fixtures for the mocked RightOffers UI tests.
//   const { test, expect } = require('../../support/fixtures');
//   test.use({ role: 'owner' });            // 'visitor' (default), 'customer', 'owner' or 'admin'
//   test('...', async ({ page, api, offers }) => { await offers.open(); ... });
// Every test also fails on uncaught page errors and on API calls the mock does not know (keeps the mock honest).
const fs = require('node:fs');
const path = require('node:path');
const base = require('@playwright/test');
const { MockApi } = require('./mock-api');

const SUPABASE_STUB = fs.readFileSync(path.resolve(__dirname, '../../shared/supabase-stub.js'), 'utf8');
const LOCAL_HOSTS = new Set(['127.0.0.1', 'localhost']);

const test = base.test.extend({
  role: ['visitor', { option: true }],
  // A PIN-code place saved on the device before the page loads, e.g. test.use({ place: { pincode: '636001', ... } }).
  place: [null, { option: true }],

  api: async ({}, use) => { await use(new MockApi()); },

  page: async ({ page, api, role, place }, use) => {
    const auth = role === 'visitor' ? null : api.users[role];
    await page.addInitScript(({ auth, place }) => {
      window.__E2E_AUTH__ = auth;
      try {
        localStorage.setItem('rightconnect-install-dismissed', '1');
        if (place) localStorage.setItem('rightconnect-place', JSON.stringify(place));
      } catch (_) { /* storage is optional */ }
    }, { auth, place });

    await page.context().route('**/*', async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.hostname === 'cdn.jsdelivr.net' && url.pathname.includes('@supabase/supabase-js')) {
        return route.fulfill({ contentType: 'text/javascript', body: SUPABASE_STUB });
      }
      // WhatsApp links open in a pop-up: answer with a blank page so the test can read the pop-up's URL.
      if (url.hostname === 'wa.me') return route.fulfill({ contentType: 'text/html', body: '<title>WhatsApp (test)</title>' });
      // No other real network: fonts, analytics, Razorpay and YouTube are all blocked.
      if (!LOCAL_HOSTS.has(url.hostname)) return route.abort();
      if (!url.pathname.startsWith('/api/v1/')) return route.continue();
      const token = (request.headers().authorization || '').replace(/^Bearer\s+/i, '') || null;
      let body = null;
      try { body = request.postData() ? JSON.parse(request.postData()) : null; } catch (_) { body = null; }
      const result = api.handle({ method: request.method(), path: url.pathname.slice('/api/v1'.length), query: url.searchParams, body, token });
      if (result.bytes) return route.fulfill({ status: result.status, body: result.bytes, contentType: result.contentType });
      return route.fulfill({ status: result.status, contentType: 'application/json', body: result.status === 204 ? '' : JSON.stringify(result.json) });
    });

    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await use(page);
    base.expect(errors, 'uncaught JavaScript errors on the page').toEqual([]);
    base.expect(api.unhandled, 'API calls the mock does not handle (add them to support/mock-api.js)').toEqual([]);
  },

  // Page helpers for RightOffers (pages/offers.html).
  offers: async ({ page }, use) => {
    await use({
      async open(search = '') {
        await page.goto(`/pages/offers.html${search}`);
        await base.expect(page.locator('#main')).toBeVisible();
      },
      card: (title) => page.locator('#grid .card').filter({ hasText: title }),
      viewer: () => page.locator('.viewer[role="dialog"]'),
      sheet: () => page.locator('.scrim .sheet'),
      toast: () => page.locator('.toast'),
      nav: (name) => page.locator(`.switcher [data-view="${name}"]`),
    });
  },
});

module.exports = { test, expect: base.expect };
