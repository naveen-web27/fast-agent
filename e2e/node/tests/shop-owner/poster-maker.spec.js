// Shop owner: the free "Create poster" maker is open to everyone; publishing needs sign-in.
const { test, expect } = require('../../support/fixtures');

test.describe('Shop owner · poster maker', () => {
  test('anyone can open the poster maker from the top menu', async ({ page, offers }) => {
    await offers.open();
    await offers.nav('poster').click();
    await expect(page).toHaveURL(/view=poster/);
    await expect(page.locator('#view-poster h1')).toHaveText('Make an eye-catching offer poster in 1 minute');
    await expect(page.locator('#view-poster canvas').first()).toBeVisible();
    await expect(page.locator('#view-poster [data-cta-publish]')).toHaveText('📣 Publish this offer');
  });

  test('publishing as a visitor asks for Google sign-in first', async ({ page, offers }) => {
    await offers.open('?view=poster');
    await page.locator('#view-poster [data-cta-publish]').click();
    await expect(offers.sheet()).toContainText('Google');
  });
});
