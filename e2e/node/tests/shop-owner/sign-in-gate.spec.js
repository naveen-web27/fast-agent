// Shop owner: the "Shop owners" tab for someone not signed in — pricing pitch and Google sign-in.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · sign-in gate', () => {
  test('shows the free-offers pitch with server prices and a Google sign-in button', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    const root = page.locator('#view-business');
    await expect(root.locator('.biz-hero')).toBeVisible();
    await expect(root.locator('.price-tag')).toContainText('₹99');
    await expect(root).toContainText('Sign in with Google to manage your shop and offers.');
    expect(api.calls('GET', '/offers/owner')).toHaveLength(0);
    await root.locator('[data-google]').click();
    const calls = await page.evaluate(() => window.__E2E_OAUTH_CALLS__);
    expect(calls[0].provider).toBe('google');
  });

  test('the "Add your shop — free" footer link opens the owner tab', async ({ page, offers }) => {
    await offers.open();
    await page.locator('footer a[data-goto="business"]').first().click();
    await expect(page.locator('#view-business')).toBeVisible();
    await expect(page).toHaveURL(/view=business/);
  });
});
