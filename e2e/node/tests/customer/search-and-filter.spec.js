// Customer: narrow the feed by category chip and by text search.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · search and filter offers', () => {
  test('category chip shows only that category and hides the big banner', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#chips [data-cat="textiles"]').click();
    await expect(page.locator('#chips [data-cat="textiles"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(offers.card('Pongal silk saree sale')).toBeVisible();
    await expect(offers.card('Christmas plum cake festival')).toHaveCount(0);
    await expect(page.locator('#spotlight')).toBeHidden();
    expect(api.calls('GET', '/offers').at(-1).query.category).toBe('textiles');
  });

  test('"All" chip brings every offer back', async ({ page, offers }) => {
    await offers.open();
    await page.locator('#chips [data-cat="textiles"]').click();
    await expect(offers.card('Christmas plum cake festival')).toHaveCount(0);
    await page.locator('#chips [data-cat=""]').click();
    await expect(offers.card('Christmas plum cake festival')).toBeVisible();
  });

  test('search box finds offers by shop name or text', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#search').fill('puffs');
    await page.locator('#search').press('Enter');
    await expect(offers.card('Evening egg puffs combo')).toBeVisible();
    await expect(offers.card('Pongal silk saree sale')).toHaveCount(0);
    await expect.poll(() => api.calls('GET', '/offers').at(-1).query.q).toBe('puffs');
  });

  test('search with no match shows the empty state', async ({ page, offers }) => {
    await offers.open();
    await page.locator('#search').fill('no-such-offer-xyz');
    await page.locator('#search').press('Enter');
    await expect(page.locator('#grid .oo-empty')).toContainText('No offers yet');
  });

  test('search input is limited to 80 characters (the API maximum)', async ({ page, offers }) => {
    await offers.open();
    await expect(page.locator('#search')).toHaveAttribute('maxlength', '80');
  });
});
