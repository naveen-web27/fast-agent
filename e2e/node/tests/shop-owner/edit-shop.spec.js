// Shop owner: edit shop details.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · edit shop', () => {
  test.use({ role: 'owner' });

  test('the form is filled with the current details and saves changes', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('[data-edit-shop="11111111-1111-4111-8111-111111111111"]').click();
    const sheet = offers.sheet();
    await expect(sheet.locator('h2')).toHaveText('Edit shop details');
    await expect(sheet.locator('#shop-name')).toHaveValue('Anbu Bakery');
    await expect(sheet.locator('#shop-phone')).toHaveValue('9876543210');
    await expect(sheet.locator('#shop-place')).toHaveValue('Salem Town (636001)');
    await sheet.locator('#shop-name').fill('Anbu Bakery & Cafe');
    await sheet.locator('button[type="submit"]').click();
    await expect(offers.toast()).toHaveText('Saved ✓');
    await expect(page.locator('[data-shop-panel] h2').first()).toHaveText('🏪 Anbu Bakery & Cafe');
    const call = api.calls('PUT', '/offers/owner/shops/11111111-1111-4111-8111-111111111111')[0];
    expect(call.body).toMatchObject({ name: 'Anbu Bakery & Cafe', pincode: '636001', area: 'Salem Town' });
  });
});
