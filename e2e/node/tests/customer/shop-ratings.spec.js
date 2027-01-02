// Customer: public star ratings appear only for shops whose owner turned them on (the API sends them with 3+ reviews),
// and the shops directory can show only 4+ rated shops. Owners switch it on in Edit shop.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop ratings', () => {
  test('shops that show their rating have stars; others do not', async ({ page, offers }) => {
    await offers.open('?view=shops');
    await expect(page.locator('#view-shops').getByText('Anbu Bakery').first()).toBeVisible();
    await expect(page.locator('.rating-badge').first()).toContainText('★ 4.6');
    await expect(page.locator('.rating-badge')).toHaveCount(1);
  });

  test('"4+ rated" keeps only well-rated shops', async ({ page, api, offers }) => {
    await offers.open('?view=shops');
    await page.locator('#shop-chips [data-top-rated]').click();
    await expect(page.locator('#shop-chips [data-top-rated]')).toHaveAttribute('aria-pressed', 'true');
    expect(api.calls('GET', '/offers/shops').at(-1).query.min_rating).toBe('4');
    await expect(page.locator('#view-shops').getByText('Kumar Textiles')).toHaveCount(0);
  });

  test('offer cards show the shop\'s stars next to its area', async ({ offers }) => {
    await offers.open();
    await expect(offers.card('Christmas plum cake festival').locator('.shop-link small')).toContainText('★ 4.6');
    await expect(offers.card('Pongal silk saree sale').locator('.shop-link small')).not.toContainText('★');
  });

  test.describe('shop owner', () => {
    test.use({ role: 'owner' });

    test('Edit shop has the "show my star rating" switch and saves it', async ({ page, api, offers }) => {
      await offers.open('?view=business');
      await page.locator('[data-shop-panel] [data-edit-shop]').first().click();
      const sheet = offers.sheet();
      await expect(sheet).toContainText('Review text stays private');
      await sheet.locator('[name="show_rating"]').check();
      await sheet.locator('button[type="submit"]').click();
      await expect.poll(() => api.calls('PUT', /\/offers\/owner\/shops\/[^/]+$/).length).toBe(1);
      expect(api.calls('PUT', /\/offers\/owner\/shops\/[^/]+$/)[0].body.show_rating).toBe(true);
    });
  });
});
