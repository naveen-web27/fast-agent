// Customer: liking and disliking offers. Visitors are asked to sign in (stops fake likes); customers' likes are saved.
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · like an offer (signed out)', () => {
  test('asks a signed-out visitor to sign in with Google and sends nothing', async ({ page, api, offers }) => {
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('[data-like]').click();
    await expect(offers.sheet()).toContainText('Sign in with Google to like or report');
    expect(api.calls('PUT', /\/vote$/)).toHaveLength(0);
    await offers.sheet().locator('[data-google]').click();
    const oauth = await page.evaluate(() => window.__E2E_OAUTH_CALLS__);
    expect(oauth[0].provider).toBe('google');
    expect(oauth[0].options.redirectTo).toContain('/pages/offers.html');
  });
});

test.describe('Customer · like an offer (signed in)', () => {
  test.use({ role: 'customer' });

  test('like adds one to the count and marks the heart; a second tap removes it', async ({ api, offers }) => {
    await offers.open();
    const like = offers.card('Christmas plum cake festival').locator('[data-like]');
    await expect(like).toContainText('12');
    await like.click();
    await expect(like).toHaveAttribute('aria-pressed', 'true');
    await expect(like).toContainText('13');
    expect(api.calls('PUT', '/offers/aaaaaaaa-0000-4000-8000-000000000001/vote')[0].body).toEqual({ value: 1 });
    await like.click();
    await expect(like).toHaveAttribute('aria-pressed', 'false');
    await expect(like).toContainText('12');
    expect(api.calls('PUT', /\/vote$/).at(-1).body).toEqual({ value: 0 });
  });

  test('sends the access token with every vote', async ({ api, offers }) => {
    await offers.open();
    await offers.card('Pongal silk saree sale').locator('[data-like]').click();
    await expect.poll(() => api.calls('PUT', /\/vote$/).length).toBe(1);
    expect(api.calls('PUT', /\/vote$/)[0].role).toBe('customer');
  });

  test('dislike in the viewer is saved without showing a public dislike count', async ({ api, offers }) => {
    await offers.open();
    await offers.card('Pongal silk saree sale').locator('.poster').click();
    const dislike = offers.viewer().locator('[data-dislike]');
    await dislike.click();
    await expect(dislike).toHaveAttribute('aria-pressed', 'true');
    await expect(dislike).not.toContainText(/\d/);
    expect(api.calls('PUT', /\/vote$/).at(-1).body).toEqual({ value: -1 });
  });

  test('an expired session asks to sign in again instead of failing silently', async ({ api, offers }) => {
    api.override('PUT', /\/vote$/, () => ({ status: 401, json: { detail: 'Invalid or expired access token' } }));
    await offers.open();
    await offers.card('Christmas plum cake festival').locator('[data-like]').click();
    await expect(offers.sheet()).toContainText('Sign in');
  });
});
