// Customer: a shop's own page — contact buttons, offers, menu card and share link.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · shop page', () => {
  test('shows the shop with call, WhatsApp and directions links', async ({ page, api, offers }) => {
    await offers.open('?shop=anbubakery1');
    const root = page.locator('#view-shop');
    await expect(root.locator('h1')).toHaveText('Anbu Bakery');
    await expect(root).toContainText('12 Cherry Road');
    await expect(root.locator('a[data-track="call"]')).toHaveAttribute('href', 'tel:+919876543210');
    await expect(root.locator('a[data-track="whatsapp"]')).toHaveAttribute('href', /^https:\/\/wa\.me\/919876543210\?text=/);
    await expect(root.locator('a[data-track="maps"]')).toHaveAttribute('href', 'https://maps.app.goo.gl/e2e');
    await expect.poll(() => api.calls('POST', '/offers/shops/anbubakery1/events').some((call) => call.body.kind === 'view')).toBe(true);
  });

  test('lists the shop\'s live offers and opens one', async ({ page, offers }) => {
    await offers.open('?shop=anbubakery1');
    const section = page.locator('#shop-section');
    await expect(section.locator('.card')).toHaveCount(2);
    await section.locator('.card').filter({ hasText: 'Evening egg puffs combo' }).locator('.poster').click();
    await expect(offers.viewer().locator('h2')).toHaveText('Evening egg puffs combo');
  });

  test('Menu tab shows the menu card pages', async ({ page, offers }) => {
    await offers.open('?shop=anbubakery1');
    await page.locator('#view-shop [data-section="menu"]').click();
    await expect(page.locator('#shop-section img')).toHaveCount(1);
  });

  test('tapping Call is counted for the owner', async ({ page, api, offers }) => {
    await offers.open('?shop=anbubakery1');
    await page.locator('#view-shop a[data-track="call"]').evaluate((link) => link.addEventListener('click', (event) => event.preventDefault()));
    await page.locator('#view-shop a[data-track="call"]').click();
    await expect.poll(() => api.calls('POST', '/offers/shops/anbubakery1/events').some((call) => call.body.kind === 'call')).toBe(true);
  });

  test('an unknown shop link shows "No shops yet" with a way back', async ({ page, offers }) => {
    await offers.open('?shop=nosuchshop1');
    await expect(page.locator('#view-shop .oo-empty')).toContainText('Shop not found');
    await page.locator('#view-shop [data-goto="offers"]').click();
    await expect(page.locator('#view-offers')).toBeVisible();
  });
});
