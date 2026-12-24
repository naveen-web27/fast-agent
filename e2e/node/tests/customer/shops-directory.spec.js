// Customer: the "Shops & menus" directory — list, category filter and name search.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · shops directory', () => {
  test('lists shops with their live offer count', async ({ page, offers }) => {
    await offers.open('?view=shops');
    await expect(page.locator('#view-shops')).toBeVisible();
    const anbu = page.locator('#shop-grid .shop-card').filter({ hasText: 'Anbu Bakery' });
    await expect(anbu).toBeVisible();
    await expect(anbu).toContainText('2 offers');
    await expect(page.locator('#shop-grid .shop-card').filter({ hasText: 'Kumar Textiles' })).toBeVisible();
  });

  test('the Shops tab in the top menu opens the directory', async ({ page, offers }) => {
    await offers.open();
    await offers.nav('shops').click();
    await expect(page).toHaveURL(/view=shops/);
    await expect(page.locator('#shop-grid .shop-card')).toHaveCount(2);
  });

  test('category chip and name search narrow the list', async ({ page, api, offers }) => {
    await offers.open('?view=shops');
    await page.locator('#shop-chips [data-cat="textiles"]').click();
    await expect(page.locator('#shop-grid .shop-card')).toHaveCount(1);
    await expect(page.locator('#shop-grid')).toContainText('Kumar Textiles');
    await page.locator('#shop-chips [data-cat=""]').click();
    await page.locator('#shop-search').fill('anbu');
    await page.locator('#shop-search').press('Enter');
    await expect(page.locator('#shop-grid .shop-card')).toHaveCount(1);
    await expect(page.locator('#shop-grid')).toContainText('Anbu Bakery');
    await expect.poll(() => api.calls('GET', '/offers/shops').at(-1).query.q).toBe('anbu');
  });

  test('a server error shows a message instead of an empty page', async ({ page, api, offers }) => {
    // Production regression (Dec 2026): GET /offers/shops answered 500 for every request.
    api.override('GET', '/offers/shops', () => ({ status: 500, json: { detail: 'Internal Server Error' } }));
    await offers.open('?view=shops');
    await expect(page.locator('#shop-grid .oo-empty')).toBeVisible();
  });
});
