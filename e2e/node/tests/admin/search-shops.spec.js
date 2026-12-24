// Admin: search shops by name, owner e-mail, phone, PIN code or shop code.
const { test, expect } = require('../../support/fixtures');

test.describe('Admin · search shops', () => {
  test.use({ role: 'admin' });

  test('searching by owner e-mail asks the server and shows only that shop', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await expect(page.locator('[data-shop-panel]')).toHaveCount(2);
    const search = page.locator('form[data-admin-search]');
    await search.locator('input[name="q"]').fill('kumar.textiles@example.com');
    await search.locator('button[type="submit"]').click();
    await expect(page.locator('[data-shop-panel]')).toHaveCount(1);
    await expect(page.locator('[data-shop-panel] h2').first()).toHaveText('🏪 Kumar Textiles');
    expect(api.calls('GET', '/offers/owner').at(-1).query).toEqual({ q: 'kumar.textiles@example.com' });
    await expect(page.locator('form[data-admin-search] input[name="q"]')).toHaveValue('kumar.textiles@example.com');
  });

  test('searching by PIN code works', async ({ page, offers }) => {
    await offers.open('?view=business');
    await page.locator('form[data-admin-search] input[name="q"]').fill('636016');
    await page.locator('form[data-admin-search] input[name="q"]').press('Enter');
    await expect(page.locator('[data-shop-panel]')).toHaveCount(1);
    await expect(page.locator('[data-shop-panel]')).toContainText('Kumar Textiles');
  });
});
