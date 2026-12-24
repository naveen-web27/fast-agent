// Customer: open an offer in the full-screen viewer, copy its coupon, move between offers and open shared links.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · offer viewer', () => {
  test('opens from a card with details, coupon and shop, and closes with Escape', async ({ page, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('.poster').click();
    const viewer = offers.viewer();
    await expect(viewer).toBeVisible();
    await expect(viewer.locator('h2')).toHaveText('Christmas plum cake festival');
    await expect(viewer).toContainText('Buy 1 kg plum cake, get 250 g free.');
    await expect(viewer.locator('[data-coupon="XMAS25"]')).toBeVisible();
    await expect(viewer.locator('.shop-box')).toContainText('Anbu Bakery');
    await expect(page).toHaveURL(/[?&]o=cakefest01/);
    await page.keyboard.press('Escape');
    await expect(viewer).toHaveCount(0);
    await expect(page).not.toHaveURL(/[?&]o=/);
  });

  test('counts the click for the shop owner stats', async ({ api, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('.poster').click();
    await expect.poll(() => api.calls('POST', '/offers/events').some((call) => call.body.kind === 'click')).toBe(true);
  });

  test('coupon button copies the code', async ({ page, context, offers, browserName }) => {
    test.skip(browserName !== 'chromium', 'clipboard permission is Chromium-only');
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('.poster').click();
    await offers.viewer().locator('[data-coupon]').click();
    await expect(offers.toast()).toHaveText('Copied ✓');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('XMAS25');
  });

  test('arrow keys move to the next and previous offer', async ({ page, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('.poster').click();
    await page.keyboard.press('ArrowRight');
    await expect(offers.viewer().locator('h2')).toHaveText('Evening egg puffs combo');
    await page.keyboard.press('ArrowLeft');
    await expect(offers.viewer().locator('h2')).toHaveText('Christmas plum cake festival');
  });

  test('a shared link (?o=slug) opens that offer directly', async ({ offers }) => {
    await offers.open('?o=saree0003');
    await expect(offers.viewer().locator('h2')).toHaveText('Pongal silk saree sale');
  });

  test('an ended or removed offer link shows a message instead of breaking', async ({ page, offers }) => {
    await offers.open('?o=gone00001');
    await expect(offers.toast()).toHaveText('This offer has ended or was removed.');
    await expect(offers.viewer()).toHaveCount(0);
    await expect(page.locator('#grid .card').first()).toBeVisible();
  });

  test('"Shop, contact & menu" opens the shop page', async ({ page, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('.poster').click();
    await offers.viewer().locator('.shop-box [data-shop="anbubakery1"]').last().click();
    await expect(page.locator('#view-shop h1')).toHaveText('Anbu Bakery');
  });
});
