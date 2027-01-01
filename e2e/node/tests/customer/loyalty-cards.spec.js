// Customer: "My loyalty cards" — needs Google sign-in; shows the customer's shop cards.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · my loyalty cards', () => {
  test('signed-out visitors are asked to sign in', async ({ page, api, offers }) => {
    await offers.open('?view=cards');
    await expect(page.locator('#view-cards')).toContainText('Sign in to see your loyalty cards.');
    await expect(page.locator('#my-cards')).toBeHidden();
    expect(api.calls('GET', '/offers/loyalty/cards')).toHaveLength(0);
  });

  test.describe('signed in', () => {
    test.use({ role: 'customer' });

    test('the My cards button opens the (empty) card list', async ({ page, offers }) => {
      await offers.open();
      await page.locator('#account').click();
      await expect(page.locator('#my-cards')).toBeVisible();
      await page.locator('#my-cards').click();
      await expect(page.locator('#view-cards h1')).toHaveText('🎟️ My loyalty cards');
      await expect(page.locator('#view-cards')).toContainText('No cards yet');
    });
  });
});
