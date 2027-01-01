// Customer: WhatsApp sign-in on RightConnect's own API (no Supabase). The code is sent and checked by /auth/whatsapp/*,
// the session is kept by rc-auth.js, survives a reload, is used for API calls, and signing out ends it on the server.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · WhatsApp sign-in', () => {
  test.beforeEach(({ api }) => {
    api.override('GET', '/auth/provider-config', () => ({ status: 200, json: { ...api.data.providerConfig, whatsapp_signin: true } }));
  });

  test('signs in with a WhatsApp code, stays signed in after reload, and signs out', async ({ page, api, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('[data-like]').click();
    await offers.sheet().locator('[data-wa-signin]').click();
    const dialog = page.locator('.rcwa-scrim');
    await dialog.locator('#rcwa-phone').fill('98765 43210');
    await dialog.locator('.rcwa-go').click();
    await expect(dialog).toContainText('+91 98765 43210');
    expect(api.calls('POST', '/auth/whatsapp/code')[0].body).toEqual({ mobile: '9876543210', purpose: 'login' });

    await dialog.locator('#rcwa-code').fill('000000');
    await expect(dialog.locator('.rcwa-error')).toHaveText('That code is wrong. Check WhatsApp and try again.');
    await dialog.locator('#rcwa-code').fill('123456');
    await expect(dialog).toHaveCount(0);
    await expect(page.locator('#account')).toBeVisible();
    await page.locator('#account').click();
    await expect(page.locator('#account-menu')).toContainText('Signed in with WhatsApp');
    await expect(page.locator('#account-sub')).toHaveText('+91 98765 43210');
    await expect(page.locator('#account-verify')).toBeHidden();
    await page.keyboard.press('Escape');
    await expect(page.locator('#account-menu')).toBeHidden();

    await offers.card('Christmas plum cake festival').locator('[data-like]').click();
    await expect.poll(() => api.calls('PUT', /\/vote$/).length).toBe(1);
    expect(api.calls('PUT', /\/vote$/)[0].role).toBe('customer');

    await page.reload();
    await expect(page.locator('#account')).toBeVisible();
    expect(api.calls('GET', '/offers/votes').at(-1).role).toBe('customer');

    await page.locator('#account').click();
    await page.locator('#logout').click();
    await expect(page.locator('#login')).toBeVisible();
    await expect.poll(() => api.calls('POST', '/auth/session/logout').length).toBe(1);
    expect(await page.evaluate(() => localStorage.getItem('rc-wa-session'))).toBeNull();
  });

  test('a wrong number is caught before sending', async ({ page, api, offers }) => {
    await offers.open();
    await page.locator('#login').click();
    await offers.sheet().locator('[data-wa-signin]').click();
    const dialog = page.locator('.rcwa-scrim');
    await dialog.locator('#rcwa-phone').fill('12345');
    await dialog.locator('.rcwa-go').click();
    await expect(dialog.locator('.rcwa-error')).toContainText('10-digit WhatsApp number');
    expect(api.calls('POST', '/auth/whatsapp/code')).toHaveLength(0);
  });
});
