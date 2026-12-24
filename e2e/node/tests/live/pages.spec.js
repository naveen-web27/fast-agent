// LIVE: the RightOffers pages load on a real server without JavaScript errors and show content (not error boxes).
// Read-only. Run: LIVE_BASE_URL=https://your-host npx playwright test --project=live
const { test, expect } = require('@playwright/test');

test.describe('Live · RightOffers pages', () => {
  test('offers page loads with the feed (cards or the empty state, never an error)', async ({ page }) => {
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.goto('/pages/offers.html');
    await expect(page).toHaveTitle(/RightOffers/);
    await expect(page.locator('#grid .card, #grid .oo-empty').first()).toBeVisible({ timeout: 20_000 });
    await expect(page.locator('#grid')).not.toContainText('Something went wrong');
    expect(errors).toEqual([]);
  });

  test('Shops & menus tab shows shops or the empty state (regression: /offers/shops returned 500)', async ({ page }) => {
    await page.goto('/pages/offers.html?view=shops');
    await expect(page.locator('#shop-grid .shop-card, #shop-grid .oo-empty').first()).toBeVisible({ timeout: 20_000 });
    await expect(page.locator('#shop-grid')).not.toContainText('Internal Server Error');
    await expect(page.locator('#shop-grid')).not.toContainText('Something went wrong');
  });

  for (const view of ['videos', 'business', 'poster', 'about', 'contact']) {
    test(`"${view}" view renders`, async ({ page }) => {
      const errors = [];
      page.on('pageerror', (error) => errors.push(error.message));
      await page.goto(`/pages/offers.html?view=${view}`);
      await expect(page.locator(`#view-${view}`)).toBeVisible();
      await expect(page.locator(`#view-${view}`)).not.toBeEmpty({ timeout: 20_000 });
      expect(errors).toEqual([]);
    });
  }

  test('Sign in is enabled (Supabase auth is configured)', async ({ page }) => {
    await page.goto('/pages/offers.html');
    await expect(page.locator('#login')).toBeEnabled({ timeout: 20_000 });
  });

  for (const path of ['/pages/terms.html', '/pages/refunds.html', '/pages/privacy.html', '/assets/offers.js', '/assets/location.js']) {
    test(`${path} is served`, async ({ request }) => {
      expect((await request.get(path)).status()).toBe(200);
    });
  }

  test('share links for ended offers and unknown shops still give a WhatsApp preview page', async ({ request }) => {
    for (const path of ['/o/endedoffer1', '/s/unknownshop1']) {
      const response = await request.get(path, { maxRedirects: 0 });
      expect(response.status(), path).toBe(200);
      const html = await response.text();
      expect(html).toContain('og:title');
      expect(html).toContain('http-equiv="refresh"');
    }
  });

  test('a RightOffers domain opens the offers page at "/" (set LIVE_OFFERS_DOMAIN_URL to check)', async ({ request }) => {
    test.skip(!process.env.LIVE_OFFERS_DOMAIN_URL, 'LIVE_OFFERS_DOMAIN_URL not set');
    const response = await request.get(process.env.LIVE_OFFERS_DOMAIN_URL);
    expect(response.status()).toBe(200);
    expect(await response.text()).toContain('RightOffers');
  });

  test('the offers page and its API answer quickly (first byte under 3 s)', async ({ request }) => {
    for (const path of ['/pages/offers.html', '/api/v1/offers/config', '/api/v1/offers?page_size=12']) {
      const started = Date.now();
      const response = await request.get(path);
      expect(response.ok(), path).toBe(true);
      expect(Date.now() - started, `${path} took too long`).toBeLessThan(3_000);
    }
  });
});
