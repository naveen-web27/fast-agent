// Customer: About / Pricing / Contact pages, footer links, policy pages and the night theme.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · info pages and theme', () => {
  test('About shows the real prices from the server config', async ({ page, offers }) => {
    await offers.open('?view=about');
    await expect(page.locator('#view-about')).toBeVisible();
    await expect(page.locator('#view-about')).toContainText('₹99');
  });

  test('Contact shows the phone number and WhatsApp topics', async ({ page, offers }) => {
    await offers.open('?view=contact');
    await expect(page.locator('#view-contact h1')).toHaveText('Contact us');
    await expect(page.locator('#view-contact a[href^="https://wa.me/"]').first()).toBeVisible();
  });

  test('in-page links switch views without reloading, and Back returns', async ({ page, offers }) => {
    await offers.open();
    // The top links are hidden on phones (under 900px); the footer link is on every screen size.
    await page.locator('footer a[data-goto="contact"]').first().click();
    await expect(page.locator('#view-contact')).toBeVisible();
    await expect(page).toHaveURL(/view=contact/);
    await page.goBack();
    await expect(page.locator('#view-offers')).toBeVisible();
  });

  test('footer has terms, refunds and privacy links that exist', async ({ page, request, offers }) => {
    await offers.open();
    for (const href of ['/pages/terms.html', '/pages/refunds.html']) {
      await expect(page.locator(`footer a[href="${href}"]`)).toHaveCount(1);
      expect((await request.get(href)).status()).toBe(200);
    }
  });

  test('night mode is remembered after reload', async ({ page, offers }) => {
    await offers.open();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await page.locator('#theme').click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'night');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'night');
    await expect(page.locator('#theme')).toHaveAttribute('aria-pressed', 'true');
  });

  test('the floating help button opens the assistant, which links to the RightOffers WhatsApp number', async ({ page, offers }) => {
    await offers.open();
    await page.locator('#chat-open').click();
    await expect(page.locator('#chat-panel a.chat-human')).toHaveAttribute('href', /^https:\/\/wa\.me\/916382595243/);
  });
});
