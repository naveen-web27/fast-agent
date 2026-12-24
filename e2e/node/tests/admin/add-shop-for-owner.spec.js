// Admin: add a shop on behalf of an owner (it moves to them when they sign in with that Gmail).
const { test, expect } = require('../../support/fixtures');

test.describe('Admin · add shop for an owner', () => {
  test.use({ role: 'admin' });

  test('the shop form has the owner e-mail field and sends it', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('.admin-panel [data-new-shop]').click();
    const sheet = offers.sheet();
    await expect(sheet.locator('#shop-owner_email')).toBeVisible();
    await sheet.locator('#shop-name').fill('Murugan Mobiles');
    await sheet.locator('#shop-category').selectOption('mobile');
    await sheet.locator('#shop-phone').fill('9845012345');
    await sheet.locator('#shop-address').fill('22 Bus Stand Road');
    await sheet.locator('#shop-place').fill('636001');
    await sheet.locator('#shop-owner_email').fill('murugan.mobiles@gmail.com');
    await sheet.locator('button[type="submit"]').click();
    await expect(offers.toast()).toHaveText('Saved ✓');
    const panel = page.locator('[data-shop-panel]').filter({ hasText: 'Murugan Mobiles' });
    await expect(panel.locator('.owner-line')).toContainText('murugan.mobiles@gmail.com');
    await expect(panel.locator('.owner-line')).toContainText('Waiting for owner to sign in');
    expect(api.calls('POST', '/offers/owner/shops')[0].body).toMatchObject({ name: 'Murugan Mobiles', owner_email: 'murugan.mobiles@gmail.com' });
  });
});
