// Customer: the offers feed loads without login — big banner, ticker, offer cards, sort tabs and "Show more".
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · browse offers feed', () => {
  test('shows live offer cards from local shops without signing in', async ({ page, offers }) => {
    await offers.open();
    await expect(page).toHaveTitle(/RightOffers/);
    await expect(offers.card('Christmas plum cake festival')).toBeVisible();
    await expect(offers.card('Evening egg puffs combo')).toBeVisible();
    await expect(offers.card('Pongal silk saree sale')).toBeVisible();
    await expect(offers.card('Christmas plum cake festival')).toContainText('Anbu Bakery');
    await expect(offers.card('Christmas plum cake festival').locator('.badge')).toHaveText('25% OFF');
    await expect(page.locator('#login')).toBeVisible();
  });

  test('shows the live count, the sponsored big banner and the ticker on the Trending tab', async ({ page, offers }) => {
    await offers.open();
    await expect(page.locator('#hero-stats')).toContainText('3');
    await expect(page.locator('#spotlight')).toBeVisible();
    await expect(page.locator('#spotlight')).toContainText('Christmas plum cake festival');
    await expect(page.locator('#ticker')).toBeVisible();
  });

  test('marks an offer ending within a day with an "Ends today" flag', async ({ offers }) => {
    await offers.open();
    await expect(offers.card('Evening egg puffs combo').locator('.flag.urgent')).toBeVisible();
  });

  test('has every sort tab and asks the API for the chosen tab', async ({ page, api, offers }) => {
    await offers.open();
    for (const tab of ['trending', 'live', 'new', 'ending', 'liked', 'festival']) {
      await expect(page.locator(`#tabs [data-tab="${tab}"]`)).toBeVisible();
    }
    await page.locator('#tabs [data-tab="ending"]').click();
    await expect(page.locator('#tabs [data-tab="ending"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(offers.card('Evening egg puffs combo')).toBeVisible();
    await expect(offers.card('Pongal silk saree sale')).toHaveCount(0);
    await expect.poll(() => api.calls('GET', '/offers').some((call) => call.query.tab === 'ending')).toBe(true);
  });

  test('shows a friendly empty state with an "add your shop" call to action', async ({ page, api, offers }) => {
    api.override('GET', '/offers', () => ({ status: 200, json: { results: [], total: 0, page: 1, page_size: 12 } }));
    api.override('GET', '/offers/videos', () => ({ status: 200, json: { results: [], total: 0, page: 1, page_size: 12 } }));
    await offers.open();
    await expect(page.locator('#grid .oo-empty')).toContainText('No offers yet');
    await page.locator('#grid [data-goto="business"]').click();
    await expect(page.locator('#view-business')).toBeVisible();
  });

  test('shows an error message (not a blank page) when the API fails', async ({ page, api, offers }) => {
    api.override('GET', '/offers', () => ({ status: 500, json: { detail: 'Internal Server Error' } }));
    await offers.open();
    await expect(page.locator('#grid .oo-empty')).toContainText('Something went wrong');
  });
});
