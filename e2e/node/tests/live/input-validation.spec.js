// LIVE: bad input is rejected with 4xx (never a 500), and oversized bodies are refused before reaching the app.
const { test, expect } = require('@playwright/test');

const API = '/api/v1/offers';

test.describe('Live · input validation', () => {
  for (const query of ['page_size=31', 'page=0', 'page=201', 'near=12', 'near=012345', 'category=bogus', 'tab=bogus', `q=${'x'.repeat(81)}`]) {
    test(`GET /offers?${query.slice(0, 20)} is rejected with 422`, async ({ request }) => {
      expect((await request.get(`${API}?${query}`)).status()).toBe(422);
    });
  }

  test('malformed slugs and ids are rejected, not looked up', async ({ request }) => {
    for (const path of [`${API}/shops/AB`, `${API}/o/${encodeURIComponent('<script>')}`, `${API}/posters/not-a-uuid`, `${API}/qr/a`]) {
      const status = (await request.get(path)).status();
      expect([404, 422], path).toContain(status);
    }
  });

  test('event counters reject empty or oversized lists', async ({ request }) => {
    expect((await request.post(`${API}/events`, { data: {} })).status()).toBe(422);
    const ids = Array.from({ length: 31 }, (_, i) => `00000000-0000-4000-8000-${String(i).padStart(12, '0')}`);
    expect((await request.post(`${API}/events`, { data: { kind: 'view', offer_ids: ids } })).status()).toBe(422);
    expect((await request.post(`${API}/events`, { data: { kind: 'hack', offer_ids: [ids[0]] } })).status()).toBe(422);
  });

  test('a review with an out-of-range rating is rejected', async ({ request }) => {
    const response = await request.post(`${API}/qr/zzzzzzzz9/reviews`, { data: { rating: 9 } });
    expect(response.status()).toBe(422);
  });

  test('request bodies over 1 MB are refused with 413', async ({ request }) => {
    const response = await request.post(`${API}/events`, {
      headers: { 'Content-Type': 'application/json' }, data: `{"kind":"view","pad":"${'x'.repeat(1_100_000)}"}`,
    });
    expect(response.status()).toBe(413);
  });
});
