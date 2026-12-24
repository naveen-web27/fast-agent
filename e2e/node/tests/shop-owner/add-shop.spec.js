// Shop owner: a signed-in user with no shop adds their first shop.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · add a shop', () => {
  // A newly signed-in user has no shops yet (the "customer" account in the mock).
  test.use({ role: 'customer' });

  async function openForm(page, offers) {
    await offers.open('?view=business');
    await page.locator('#view-business [data-new-shop]').click();
    await expect(offers.sheet().locator('h2')).toHaveText('Add your shop');
    return offers.sheet();
  }

  test('new owners see the pitch and an "Add your shop" button', async ({ page, offers }) => {
    await offers.open('?view=business');
    await expect(page.locator('#view-business .biz-hero')).toBeVisible();
    await expect(page.locator('#view-business [data-new-shop]')).toHaveText('Add your shop');
    await expect(page.locator('#view-business')).toContainText('customer.e2e@example.com');
  });

  test('a place (PIN code) is required before saving', async ({ page, api, offers }) => {
    const sheet = await openForm(page, offers);
    await sheet.locator('#shop-name').fill('Selvi Stores');
    await sheet.locator('#shop-phone').fill('9876512345');
    await sheet.locator('#shop-address').fill('7 Market Street');
    await sheet.locator('#shop-place').fill('');
    await sheet.locator('button[type="submit"]').click();
    await expect(sheet.locator('.error')).toHaveText('Type your town or PIN and pick it from the list.');
    expect(api.calls('POST', '/offers/owner/shops')).toHaveLength(0);
  });

  test('server validation errors are shown in the form', async ({ page, offers }) => {
    const sheet = await openForm(page, offers);
    await sheet.locator('#shop-name').fill('S');
    await sheet.locator('#shop-phone').fill('9876512345');
    await sheet.locator('#shop-address').fill('7 Market Street');
    await sheet.locator('#shop-place').fill('636001');
    await sheet.locator('button[type="submit"]').click();
    await expect(sheet.locator('.error')).toHaveText('Shop name is too short');
    await expect(sheet.locator('button[type="submit"]')).toBeEnabled();
  });

  test('saves the shop and shows it in the dashboard', async ({ page, api, offers }) => {
    const sheet = await openForm(page, offers);
    await sheet.locator('#shop-name').fill('Selvi Stores');
    await sheet.locator('#shop-category').selectOption('grocery');
    await sheet.locator('#shop-phone').fill('9876512345');
    await sheet.locator('#shop-address').fill('7 Market Street');
    await sheet.locator('#shop-place').fill('636001');
    await sheet.locator('#shop-about').fill('Rice, dal and daily needs');
    await sheet.locator('button[type="submit"]').click();
    await expect(offers.toast()).toHaveText('Saved ✓');
    await expect(page.locator('[data-shop-panel] h2').first()).toHaveText('🏪 Selvi Stores');
    const body = api.calls('POST', '/offers/owner/shops')[0].body;
    expect(body).toMatchObject({ name: 'Selvi Stores', category: 'grocery', phone: '9876512345', address: '7 Market Street',
      pincode: '636001', about: 'Rice, dal and daily needs', takes_orders: true, owner_email: null });
  });
});
