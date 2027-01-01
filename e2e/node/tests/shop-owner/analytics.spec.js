// Shop owner: the sticky shop bar, the analytics sheet, and the poster maker that goes straight into a new offer.
const { test, expect } = require('../../support/fixtures');

const SHOP = '11111111-1111-4111-8111-111111111111';

test.describe('Shop owner · analytics and shop bar', () => {
  test.use({ role: 'owner' });

  test('the shop bar stays visible while scrolling the shop', async ({ page, offers }) => {
    await offers.open('?view=business');
    const bar = page.locator(`[data-shop-panel="${SHOP}"] .shop-bar`);
    await expect(bar).toContainText('Anbu Bakery');
    await page.locator(`[data-shop-panel="${SHOP}"] [data-qr-panel]`).scrollIntoViewIfNeeded();
    await expect(bar).toBeInViewport();
    await expect(bar.locator('[data-analytics]')).toBeVisible();
  });

  test('owners with a shop see it first (pitch folded) and the section tabs stay visible', async ({ page, offers }, info) => {
    await offers.open('?view=business');
    await expect(page.locator('#view-business .pitch-fold')).toBeVisible();
    await expect(page.locator('#view-business .pitch-fold .biz-hero')).toBeHidden();
    await page.locator(`[data-shop-panel="${SHOP}"] [data-qr-panel]`).scrollIntoViewIfNeeded();
    await expect(page.locator('.switcher [data-view="business"]')).toBeInViewport();
    if (info.project.name !== 'mobile') await expect(page.locator('.switcher-sep')).toHaveText('For shops');
  });

  test('analytics shows totals, the funnel, busy hours, areas and past offers', async ({ page, api, offers }) => {
    await offers.open('?view=business');
    await page.locator(`[data-shop-panel="${SHOP}"] .shop-bar [data-analytics]`).click();
    const sheet = offers.sheet();
    await expect(sheet.locator('h2')).toContainText('Analytics · Anbu Bakery');
    await expect(sheet.locator('.stats .stat')).toHaveCount(4);
    await expect(sheet.locator('.an-chart rect.b-views')).toHaveCount(7);
    await expect(sheet.locator('.an-step')).toHaveCount(4);
    await expect(sheet).toContainText('Busiest time: 7 pm');
    await expect(sheet.locator('.an-areas')).toContainText('Salem');
    await expect(sheet.locator('.an-offer')).toHaveCount(2);
    await expect(sheet.locator('.an-offer').nth(1)).toContainText('Deleted');
    expect(api.calls('GET', `/offers/owner/shops/${SHOP}/analytics`)[0].query.days).toBe('30');
    await sheet.locator('[data-an-days="7"]').click();
    await expect(sheet.locator('[data-an-days="7"]')).toHaveAttribute('aria-pressed', 'true');
    expect(api.calls('GET', `/offers/owner/shops/${SHOP}/analytics`)[1].query.days).toBe('7');
  });

  test('a poster made in the shop poster maker opens the new offer form with it, no download needed', async ({ page, offers }) => {
    await offers.open('?view=business');
    await page.locator(`[data-shop-panel="${SHOP}"] .shop-bar [data-poster-maker]`).click();
    const sheet = offers.sheet();
    await sheet.locator('[name="mk_title"]').fill('Plum cake ₹299');
    await sheet.locator('[name="mk_discount"]').fill('25% OFF');
    await sheet.locator('[data-maker-publish]').click();
    const form = offers.sheet();
    await expect(form.locator('h2')).toContainText('New offer · Anbu Bakery');
    await expect(form.locator('#poster-drop img')).toBeVisible();
    await expect(form.locator('input[name="title"]')).toHaveValue('Plum cake ₹299');
    await expect(form.locator('input[name="discount_label"]')).toHaveValue('25% OFF');
  });
});
