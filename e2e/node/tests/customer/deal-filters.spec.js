// Customer: filter offers by deal type (Buy 1 Get 1, combo, % off…) and minimum discount. Deal types picked by the
// owner show as they are; ones detected from the offer text are marked "auto" and explained as maybe not exact.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · deal types and discounts', () => {
  test('a deal chip shows only that deal type', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#deal-chips [data-deal="combo"]').click();
    await expect(page.locator('#deal-chips [data-deal="combo"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(offers.card('Evening egg puffs combo')).toBeVisible();
    await expect(offers.card('Christmas plum cake festival')).toHaveCount(0);
    expect(api.calls('GET', '/offers').at(-1).query.deal).toBe('combo');
    await page.locator('#deal-chips [data-deal=""]').click();
    await expect(offers.card('Christmas plum cake festival')).toBeVisible();
  });

  test('a minimum-discount chip keeps offers with at least that discount', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#deal-chips [data-min-pct="25"]').click();
    await expect(offers.card('Christmas plum cake festival')).toBeVisible();
    await expect(offers.card('Pongal silk saree sale')).toBeVisible();
    await expect(offers.card('Evening egg puffs combo')).toHaveCount(0);
    expect(api.calls('GET', '/offers').at(-1).query.min_discount).toBe('25');
  });

  test('owner-picked deals show plainly; detected ones say "auto" and explain it in the viewer', async ({ page, offers }) => {
    await offers.open();
    await expect(offers.card('Christmas plum cake festival').locator('.deal-badge')).toHaveText('🏷️ 25% off');
    await expect(offers.card('Christmas plum cake festival').locator('.deal-badge.auto')).toHaveCount(0);
    const auto = offers.card('Evening egg puffs combo').locator('.deal-badge.auto');
    await expect(auto).toContainText('Combo');
    await expect(auto).toContainText('auto');
    await offers.card('Evening egg puffs combo').locator('[data-open]').first().click();
    await expect(page.locator('.viewer .deal-note')).toContainText('may not be exact');
  });

  test.describe('shop owner', () => {
    test.use({ role: 'owner' });

    test('the offer form lets the owner pick the deal type and discount', async ({ page, api, offers }) => {
      await offers.open('?view=business');
      await page.locator('.owner-offer').first().waitFor();
      await page.locator('.panel [data-new-offer]').last().click();
      const sheet = offers.sheet();
      await expect(sheet.locator('#offer-deal option')).toHaveCount(9);
      await expect(sheet.locator('#offer-deal')).toHaveValue('');
      await sheet.locator('#offer-deal').selectOption('bogo');
      await sheet.locator('#offer-discount-pct').fill('50');
      await expect(sheet.locator('#offer-deal')).toHaveValue('bogo');
    });
  });
});
