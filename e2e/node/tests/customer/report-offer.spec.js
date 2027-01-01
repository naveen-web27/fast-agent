// Customer: report a wrong, fake or abusive offer to the RightOffers team.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · report an offer', () => {
  test('signed-out visitors must sign in before reporting', async ({ api, offers }) => {
    await offers.open('?o=saree0003');
    await offers.viewer().locator('[data-report]').click();
    await expect(offers.sheet()).toContainText('Sign in to like or report');
    expect(api.calls('POST', /\/report$/)).toHaveLength(0);
  });

  test.describe('signed in', () => {
    test.use({ role: 'customer' });

    test('sends the chosen reason and note, then thanks the customer', async ({ api, offers }) => {
      await offers.open('?o=saree0003');
      await offers.viewer().locator('[data-report]').click();
      const sheet = offers.sheet();
      await expect(sheet.locator('h2')).toHaveText('Report this offer');
      await sheet.locator('input[name="reason"][value="fake"]').check();
      await sheet.locator('textarea[name="note"]').fill('Shop is closed for a month');
      await sheet.locator('button[type="submit"]').click();
      await expect(offers.toast()).toHaveText('Thank you. Our team will check it.');
      await expect(sheet).toHaveCount(0);
      expect(api.calls('POST', '/offers/aaaaaaaa-0000-4000-8000-000000000003/report')[0].body)
        .toEqual({ reason: 'fake', note: 'Shop is closed for a month' });
    });

    test('shows the server message when the report is refused (e.g. rate limit)', async ({ api, offers }) => {
      api.override('POST', /\/report$/, () => ({ status: 429, json: { detail: 'Too many requests. Please slow down and try again shortly.' } }));
      await offers.open('?o=saree0003');
      await offers.viewer().locator('[data-report]').click();
      await offers.sheet().locator('button[type="submit"]').click();
      await expect(offers.sheet().locator('.error')).toHaveText('Too many requests. Please slow down and try again shortly.');
    });

    test('Cancel closes the form without sending', async ({ api, offers }) => {
      await offers.open('?o=saree0003');
      await offers.viewer().locator('[data-report]').click();
      await offers.sheet().locator('[data-close]').click();
      await expect(offers.sheet()).toHaveCount(0);
      expect(api.calls('POST', /\/report$/)).toHaveLength(0);
    });
  });
});
