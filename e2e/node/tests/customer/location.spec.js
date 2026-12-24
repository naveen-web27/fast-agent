// Customer: the chosen town / PIN code is sent with every list so nearby shops come first.
const { test, expect } = require('../../support/fixtures');

const SALEM = { pincode: '636001', area: 'Salem Town', district: 'Salem' };

test.describe('Customer · location (PIN code)', () => {
  test('without a place, the page asks the visitor to choose their area', async ({ page, offers }) => {
    await offers.open();
    await expect(page.locator('#loc-prompt')).toContainText('Choose your area');
    await expect(page.locator('#hero-town')).toHaveText('Namma Oorula Offers');
  });

  test.describe('with a saved place', () => {
    test.use({ place: SALEM });

    test('the hero shows the town and feeds are asked for nearby offers', async ({ page, api, offers }) => {
      await offers.open();
      await expect(page.locator('#hero-town')).toContainText('Salem Town');
      await expect(page.locator('#loc-prompt')).toBeEmpty();
      await expect.poll(() => api.calls('GET', '/offers').length).toBeGreaterThan(0);
      expect(api.calls('GET', '/offers')[0].query).toMatchObject({ near: '636001', near_city: 'Salem' });
      expect(api.calls('GET', '/offers/spotlight')[0].query).toMatchObject({ near: '636001' });
    });
  });
});
