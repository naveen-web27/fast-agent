// Customer: share an offer on WhatsApp — copies the short /o/<slug> link, opens WhatsApp and counts the share.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · share an offer', () => {
  test('copies the short link, opens WhatsApp with the offer text and counts the share', async ({ page, context, api, offers, browserName }) => {
    test.skip(browserName !== 'chromium', 'clipboard permission is Chromium-only');
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await offers.open();
    const popup = page.waitForEvent('popup');
    await offers.card('Christmas plum cake festival').locator('[data-share]').click();
    const whatsapp = await popup;
    expect(whatsapp.url()).toMatch(/^https:\/\/wa\.me\/\?text=/);
    const text = new URL(whatsapp.url()).searchParams.get('text');
    expect(text).toContain('25% OFF · Christmas plum cake festival — Anbu Bakery');
    expect(text).toContain('/o/cakefest01');
    await expect(offers.toast()).toHaveText('Link copied ✓ Opening WhatsApp…');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toMatch(/\/o\/cakefest01$/);
    await expect.poll(() => api.calls('POST', '/offers/events').some((call) => call.body.kind === 'share')).toBe(true);
  });
});
