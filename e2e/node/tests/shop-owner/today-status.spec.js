// Shop owner: set today's status on a live offer (Out of stock, Crowded, Ending soon, back to Live).
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · today\'s offer status', () => {
  test.use({ role: 'owner' });

  test('"Out of stock" is saved and shown as pressed', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    const offer = page.locator('.owner-offer').filter({ hasText: 'Christmas plum cake festival' });
    await offer.locator('[data-today="out_of_stock"]').click();
    await expect(offers.toast()).toHaveText('Status updated ✓');
    await expect(page.locator('.owner-offer').filter({ hasText: 'Christmas plum cake festival' }).locator('[data-today="out_of_stock"]'))
      .toHaveAttribute('aria-pressed', 'true');
    expect(api.calls('PUT', '/offers/owner/offers/aaaaaaaa-0000-4000-8000-000000000001/today')[0].body).toEqual({ status: 'out_of_stock' });
  });

  test('"Starts at…" asks for a time before saving', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator('.owner-offer').first().locator('[data-today="starts_at"]').click();
    await expect(offers.sheet().locator('h2')).toHaveText('When does this offer go live today?');
    expect(api.calls('PUT', /\/today$/)).toHaveLength(0);
  });
});
