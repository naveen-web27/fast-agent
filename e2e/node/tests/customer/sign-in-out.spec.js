// Customer: sign in with Google from the top bar and sign out again.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · sign in and out', () => {
  test('Sign in starts Google sign-in and returns to the same page', async ({ page, offers }) => {
    await offers.open('?view=shops');
    await page.locator('#login').click();
    const calls = await page.evaluate(() => window.__E2E_OAUTH_CALLS__);
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ provider: 'google' });
    expect(calls[0].options.redirectTo).toMatch(/\/pages\/offers\.html$/);
    expect(await page.evaluate(() => sessionStorage.getItem('oor-offers-return'))).toBe('?view=shops');
  });

  test.describe('signed in', () => {
    test.use({ role: 'customer' });

    test('shows Sign out, and signing out returns to the visitor view', async ({ page, offers }) => {
      await offers.open();
      await expect(page.locator('#account')).toBeVisible();
      await expect(page.locator('#login')).toBeHidden();
      await page.locator('#account').click();
      await expect(page.locator('#account-menu')).toContainText('Signed in with Google');
      await page.locator('#logout').click();
      await expect(page.locator('#login')).toBeVisible();
      await expect(page.locator('#account')).toBeHidden();
      await expect(page.locator('#my-cards')).toBeHidden();
    });

    test('offers the optional "new offer alerts" mobile banner and saves it', async ({ page, api, offers }) => {
      await offers.open();
      const banner = page.locator('#member-slot .member-banner');
      await expect(banner).toBeVisible();
      await banner.locator('input[name="phone"]').fill('9876501234');
      await banner.locator('button[type="submit"]').click();
      await expect(offers.toast()).toHaveText('Saved ✓');
      await expect(banner).toHaveCount(0);
      expect(api.calls('PUT', '/offers/member')[0].body).toMatchObject({ phone: '9876501234' });
    });
  });
});
