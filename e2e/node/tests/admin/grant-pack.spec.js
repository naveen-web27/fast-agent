// Admin: give a poster pack when the owner paid by cash or UPI.
const { test, expect } = require('../../support/fixtures');

test.describe('Admin · give a poster pack', () => {
  test.use({ role: 'admin' });

  test('sends the amount in paise with slots/days and confirms', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('[data-grant="22222222-2222-4222-8222-222222222222"]').click();
    const sheet = offers.sheet();
    await expect(sheet.locator('h2')).toContainText('Give a poster pack · Kumar Textiles');
    await expect(sheet.locator('#grant-amount')).toHaveValue('99');
    await sheet.locator('#grant-amount').fill('199');
    await sheet.locator('#grant-slots').fill('2');
    await sheet.locator('#grant-days').fill('45');
    await sheet.locator('#grant-note').fill('UPI ref 1234');
    await sheet.locator('button[type="submit"]').click();
    await expect(offers.toast()).toHaveText('Pack added ✓');
    expect(api.calls('POST', '/offers/owner/shops/22222222-2222-4222-8222-222222222222/packs/grant')[0].body)
      .toEqual({ kind: 'posters', amount_paise: 19900, note: 'UPI ref 1234', slots: 2, video_slots: null, days: 45 });
  });

  test('empty counts fall back to the normal pack (sent as null)', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('[data-grant="11111111-1111-4111-8111-111111111111"]').click();
    await offers.sheet().locator('button[type="submit"]').click();
    await expect(offers.toast()).toHaveText('Pack added ✓');
    expect(api.calls('POST', /\/packs\/grant$/)[0].body).toMatchObject({ amount_paise: 9900, slots: null, video_slots: null, days: null });
  });

  test('a server refusal is shown in the form', async ({ page, api, offers }) => {
    api.override('POST', /\/packs\/grant$/, () => ({ status: 403, json: { detail: 'Only RightConnect admins can do this.' } }));
    await offers.open('?view=business');
    await page.locator('[data-grant="11111111-1111-4111-8111-111111111111"]').click();
    await offers.sheet().locator('button[type="submit"]').click();
    await expect(offers.sheet().locator('.error')).toHaveText('Only RightConnect admins can do this.');
  });
});
