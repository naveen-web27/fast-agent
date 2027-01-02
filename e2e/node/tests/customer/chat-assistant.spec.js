// Customer: the chat assistant (same answers as the WhatsApp bot): welcome with quick buttons, offers as cards that open
// the offer viewer, a shop's menu link, and the visitor's chosen area is sent along.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · chat assistant', () => {
  test.use({ place: { pincode: '636001', area: 'Salem Town', district: 'Salem', state: 'Tamil Nadu' } });

  test('welcomes, answers a quick button with offer cards and opens an offer', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#chat-open').click();
    const panel = page.locator('#chat-panel');
    await expect(panel.locator('.chat-msg.bot').first()).toContainText('Welcome to RightOffers');
    expect(api.calls('POST', '/offers/bot')[0].body).toEqual({ text: '', pincode: '636001' });
    await panel.locator('[data-chat-say="deals"]').first().click();
    await expect(panel.locator('.chat-msg.me')).toHaveText('🏷️ Best deals');
    await expect(panel.locator('.chat-offer')).toHaveCount(2);
    await expect(panel.locator('.chat-offer').nth(1)).toContainText('(auto)');
    await panel.locator('.chat-offer').first().click();
    await expect(page.locator('.viewer h2')).toHaveText('Christmas plum cake festival');
  });

  test('typed questions get answers; "menu <shop>" links to the shop', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#chat-open').click();
    const panel = page.locator('#chat-panel');
    await expect(panel.locator('.chat-msg.bot')).toHaveCount(1);
    await panel.locator('#chat-input').fill('menu anbu');
    await panel.locator('#chat-input').press('Enter');
    await expect(panel.locator('.chat-buttons a')).toHaveAttribute('href', /\/s\/anbu/);
    expect(api.calls('POST', '/offers/bot').at(-1).body.text).toBe('menu anbu');
    await page.locator('#chat-close').click();
    await expect(panel).toBeHidden();
  });
});
