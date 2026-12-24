// Customer: the "Offer videos" tab (YouTube Shorts / Instagram Reels from shops).
const { test, expect } = require('../../support/fixtures');

test.describe('Customer · offer videos', () => {
  test('lists live videos with their shop', async ({ page, offers }) => {
    await offers.open('?view=videos');
    await expect(page.locator('#view-videos')).toBeVisible();
    const reel = page.locator('#video-grid .reel').filter({ hasText: 'Fresh cakes video' });
    await expect(reel).toBeVisible();
    await expect(reel).toContainText('Anbu Bakery');
  });

  test('tapping a video plays it in a sheet and counts the play', async ({ page, api, offers }) => {
    await offers.open('?view=videos');
    await page.locator('#video-grid .reel').first().click();
    await expect(offers.sheet().locator('h2')).toHaveText('Fresh cakes video');
    await expect(offers.sheet().locator('iframe')).toHaveAttribute('src', /youtube-nocookie\.com\/embed\/e2eVideo01/);
    await expect.poll(() => api.calls('POST', /\/videos\/[^/]+\/play$/).length).toBe(1);
  });

  test('liking a video asks a signed-out visitor to sign in', async ({ page, api, offers }) => {
    await offers.open('?view=videos');
    await page.locator('#video-grid .reel').first().click();
    await offers.sheet().locator('[data-video-like]').click();
    await expect(offers.sheet()).toContainText('Sign in');
    expect(api.calls('PUT', /\/videos\/[^/]+\/like$/)).toHaveLength(0);
  });

  test.describe('signed in', () => {
    test.use({ role: 'customer' });

    test('a customer can like a video', async ({ page, api, offers }) => {
      await offers.open('?view=videos');
      await page.locator('#video-grid .reel').first().click();
      await offers.sheet().locator('[data-video-like]').click();
      await expect.poll(() => api.calls('PUT', /\/videos\/[^/]+\/like$/).length).toBe(1);
      expect(api.calls('PUT', /\/videos\/[^/]+\/like$/)[0].body).toEqual({ liked: true });
    });
  });
});
