// Shop owner: the dashboard — own shop, stats, offers, menu, table QR; no admin tools.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · dashboard', () => {
  test.use({ role: 'owner' });

  test('shows the owner\'s shop with stats and offers', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    const panel = page.locator('[data-shop-panel="11111111-1111-4111-8111-111111111111"]');
    await expect(panel.locator('h2').first()).toHaveText('🏪 Anbu Bakery');
    await expect(panel.locator('.stats')).toContainText('Views');
    await expect(panel.locator('.owner-offer')).toHaveCount(2);
    await expect(panel.locator('.owner-offer').first()).toContainText('Christmas plum cake festival');
    await expect(panel.locator('[data-qr-panel]')).toContainText('Table QR');
    expect(api.calls('GET', '/offers/owner')[0].role).toBe('owner');
  });

  test('shows the free-offer results card and the "+ New offer poster" button', async ({ page, offers }) => {
    await offers.open('?view=business');
    const panel = page.locator('[data-shop-panel]').first();
    await expect(panel.locator('.proof')).toContainText('Your results so far');
    await expect(panel.locator('[data-new-offer]').first()).toBeVisible();
  });

  test('does not show any admin tools', async ({ page, offers }) => {
    await offers.open('?view=business');
    await expect(page.locator('[data-shop-panel]').first()).toBeVisible();
    await expect(page.locator('.admin-panel')).toHaveCount(0);
    await expect(page.locator('[data-grant]')).toHaveCount(0);
    await expect(page.locator('[data-banner]')).toHaveCount(0);
    await expect(page.locator('#shop-owner_email')).toHaveCount(0);
  });

  test('"+ New offer poster" opens the offer form and requires a poster', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('.owner-offer').first().waitFor();
    await page.locator('.panel [data-new-offer]').last().click();
    const sheet = offers.sheet();
    await expect(sheet.locator('h2')).toContainText('New offer · Anbu Bakery');
    await sheet.locator('input[name="title"]').fill('Weekend cake offer');
    await sheet.locator('button[type="submit"]').click();
    await expect(sheet.locator('.error')).toHaveText('Choose a poster first.');
    expect(api.calls('POST', /\/offers\/owner\/shops\/[^/]+\/offers$/)).toHaveLength(0);
  });

  test('an API error loading the dashboard is shown to the owner', async ({ page, api, offers }) => {
    api.override('GET', '/offers/owner', () => ({ status: 503, json: { detail: 'Supabase authentication is not configured' } }));
    await offers.open('?view=business');
    await expect(page.locator('#view-business .oo-empty')).toHaveText('Supabase authentication is not configured');
  });
});
