// LIVE: public RightOffers API answers with the documented shapes. Read-only.
const { test, expect } = require('@playwright/test');

const API = '/api/v1/offers';

test.describe('Live · public RightOffers API', () => {
  test('GET /offers/config returns prices and limits from the server', async ({ request }) => {
    const response = await request.get(`${API}/config`);
    expect(response.status()).toBe(200);
    const config = await response.json();
    for (const key of ['available', 'pack_amount_paise', 'pack_days', 'free_publishes', 'boost_amount_paise', 'qr_amount_paise',
      'max_days', 'categories', 'festivals', 'max_poster_kb']) {
      expect(config, key).toHaveProperty(key);
    }
    expect(config.pack_amount_paise).toBeGreaterThan(0);
    expect(config.categories).toContain('food');
  });

  test('GET /offers returns a page of live offers', async ({ request }) => {
    const response = await request.get(`${API}?page_size=5&tab=trending`);
    expect(response.status()).toBe(200);
    const page = await response.json();
    expect(page).toMatchObject({ page: 1, page_size: 5 });
    expect(Array.isArray(page.results)).toBe(true);
    expect(page.results.length).toBeLessThanOrEqual(5);
    for (const offer of page.results) {
      expect(offer).toHaveProperty('slug');
      expect(offer).toHaveProperty('shop.name');
      expect(new Date(offer.ends_at).getTime()).toBeGreaterThan(Date.now());
      // Public offer cards must never carry the shop's phone or the owner's e-mail.
      expect(offer.shop).not.toHaveProperty('phone');
      expect(JSON.stringify(offer)).not.toMatch(/owner_email|auth_id/);
    }
  });

  for (const tab of ['trending', 'live', 'new', 'ending', 'liked', 'festival']) {
    test(`GET /offers?tab=${tab} works`, async ({ request }) => {
      expect((await request.get(`${API}?tab=${tab}&page_size=1`)).status()).toBe(200);
    });
  }

  test('GET /offers/shops (Shops & menus) answers 200 for every filter', async ({ request }) => {
    for (const query of ['', '?page_size=18', '?category=food', '?q=a', '?near=636001&near_city=Salem']) {
      const response = await request.get(`${API}/shops${query}`);
      expect(response.status(), `/offers/shops${query}`).toBe(200);
      const page = await response.json();
      for (const shop of page.results) {
        for (const key of ['slug', 'name', 'phone', 'takes_orders', 'home_delivery', 'table_booking', 'order_note', 'offer_count']) {
          expect(shop, key).toHaveProperty(key);
        }
      }
    }
  });

  test('a shop from the directory opens, with its offers and menu', async ({ request }) => {
    const list = await request.get(`${API}/shops?page_size=1`);
    expect(list.status()).toBe(200);
    const shops = await list.json();
    test.skip(!shops.results?.length, 'no shops in this environment');
    const response = await request.get(`${API}/shops/${shops.results[0].slug}`);
    expect(response.status()).toBe(200);
    const shop = await response.json();
    expect(Array.isArray(shop.offers)).toBe(true);
    expect(Array.isArray(shop.menu)).toBe(true);
  });

  test('GET /offers/spotlight and /offers/videos answer', async ({ request }) => {
    expect((await request.get(`${API}/spotlight?near=636001`)).status()).toBe(200);
    const videos = await request.get(`${API}/videos?page_size=3`);
    expect(videos.status()).toBe(200);
    expect(await videos.json()).toHaveProperty('results');
  });

  test('unknown offer, shop and QR codes answer 404 with a JSON message', async ({ request }) => {
    for (const [path, detail] of [[`${API}/o/zzzzzzzz9`, 'This offer has ended or was removed.'], [`${API}/shops/zzzzzzzz9`, 'Shop not found'],
      [`${API}/qr/zzzzzzzz9`, 'This QR code is not active.']]) {
      const response = await request.get(path);
      expect(response.status(), path).toBe(404);
      expect(await response.json()).toEqual({ detail });
    }
  });

  test('health check answers', async ({ request }) => {
    expect((await request.get('/api/v1/health')).status()).toBe(200);
  });
});
