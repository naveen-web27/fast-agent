// Customer (diner): scan a shop's table QR, see the menu and leave a private star review — no login.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · table QR review', () => {
  test('QR page shows the shop, menu and review choices without the site menu', async ({ page, api, offers }) => {
    await offers.open('?qr=anbubakery1');
    const root = page.locator('#view-qr');
    await expect(root.locator('h1')).toHaveText('Anbu Bakery');
    await expect(page.locator('body')).toHaveClass(/qr-mode/);
    await expect(root.locator('[data-qr-go="menu"]')).toBeVisible();
    await expect(root.locator('[data-qr-go="review"]')).toBeVisible();
    await expect.poll(() => api.calls('POST', '/offers/shops/anbubakery1/events').some((call) => call.body.kind === 'scan')).toBe(true);
  });

  test('a scan is counted once per browser session', async ({ page, api, offers }) => {
    await offers.open('?qr=anbubakery1');
    await expect(page.locator('#view-qr h1')).toBeVisible();
    await page.reload();
    await expect(page.locator('#view-qr h1')).toBeVisible();
    expect(api.calls('POST', '/offers/shops/anbubakery1/events').filter((call) => call.body.kind === 'scan')).toHaveLength(1);
  });

  test('sending without stars asks the diner to rate first', async ({ page, api, offers }) => {
    await offers.open('?qr=anbubakery1&go=review');
    await page.locator('.rate-form button[type="submit"]').click();
    await expect(page.locator('.rate-form .error')).toHaveText('Tap the stars to rate first.');
    expect(api.calls('POST', /\/reviews$/)).toHaveLength(0);
  });

  test('an invalid mobile number is caught before sending', async ({ page, api, offers }) => {
    await offers.open('?qr=anbubakery1&go=review');
    await page.locator('[data-star="4"]').click();
    await page.locator('#rate-mobile').fill('12345');
    await page.locator('.rate-form button[type="submit"]').click();
    await expect(page.locator('.rate-form .error')).toHaveText('Enter a valid 10-digit mobile number.');
    expect(api.calls('POST', /\/reviews$/)).toHaveLength(0);
  });

  test('a mobile number needs the consent tick', async ({ page, offers }) => {
    await offers.open('?qr=anbubakery1&go=review');
    await page.locator('[data-star="5"]').click();
    await page.locator('#rate-mobile').fill('9876501234');
    await page.locator('.rate-form button[type="submit"]').click();
    await expect(page.locator('.rate-form .error')).toHaveText('Please tick the box to agree.');
  });

  test('a complete review is sent and thanked', async ({ page, api, offers }) => {
    await offers.open('?qr=anbubakery1&go=review');
    await page.locator('[data-star="5"]').click();
    await page.locator('#rate-comment').fill('Tasty cakes and quick service');
    await page.locator('#rate-name').fill('Priya');
    await page.locator('#rate-mobile').fill('98765 01234');
    await page.locator('.rate-form input[name="consent"]').check();
    await page.locator('.rate-form button[type="submit"]').click();
    await expect(page.locator('.rate-done')).toContainText('Thank you! Your feedback reached Anbu Bakery.');
    const body = api.calls('POST', '/offers/qr/anbubakery1/reviews')[0].body;
    expect(body).toMatchObject({ rating: 5, name: 'Priya', mobile: '9876501234', consent: true });
    expect(body.comment).toContain('Tasty cakes and quick service');
    expect(body.device).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
  });

  test('an inactive QR code says so and links to all offers', async ({ page, offers }) => {
    await offers.open('?qr=notactive1');
    await expect(page.locator('#view-qr')).toContainText('This QR code is not active.');
    await expect(page.locator('#view-qr a.qr-more')).toHaveAttribute('href', '/pages/offers.html');
  });
});
