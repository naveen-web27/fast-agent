// Customer safety: text and links written by shop owners are shown as plain text, never run as code.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · safe rendering of shop content', () => {
  test('HTML in an offer title, details and shop name is not executed', async ({ page, api, offers }) => {
    const evil = '<img src=x onerror="window.__xss=1">';
    api.offers[0].title = `Big sale ${evil}`;
    api.offers[0].details = `<script>window.__xss=2</script>`;
    api.offers[0].shop = { ...api.offers[0].shop, name: `Shop ${evil}` };
    await offers.open();
    await expect(page.locator('#grid .card').first().locator('h3')).toHaveText(`Big sale ${evil}`);
    await page.locator('#grid .card').first().locator('.poster').click();
    await expect(offers.viewer().locator('.details')).toHaveText('<script>window.__xss=2</script>');
    expect(await page.evaluate(() => window.__xss)).toBeUndefined();
  });

  test('javascript: order links are never rendered as links', async ({ page, api, offers }) => {
    api.offers[0].order_url = 'javascript:window.__xss=3';
    await offers.open('?o=cakefest01');
    await expect(offers.viewer()).toBeVisible();
    await expect(offers.viewer().locator('[data-order]')).toHaveCount(0);
    expect(await page.locator('a[href^="javascript:"]').count()).toBe(0);
  });
});
