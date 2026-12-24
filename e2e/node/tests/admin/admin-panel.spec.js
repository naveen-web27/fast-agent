// Admin: platform admins see every shop with owner e-mail and claim status, plus the admin tools.
const { test, expect } = require('../../support/fixtures');

test.describe('Admin · manage shops panel', () => {
  test.use({ role: 'admin' });

  test('shows the admin panel and shops across the platform', async ({ page, offers }) => {
    await offers.open('?view=business');
    await expect(page.locator('.admin-panel h2')).toHaveText('🛠 Admin: manage shops');
    await expect(page.locator('[data-shop-panel]')).toHaveCount(2);
    await expect(page.locator('#view-business .biz-hero')).toHaveCount(0);
  });

  test('shows each shop\'s owner e-mail and whether the owner has signed in', async ({ page, offers }) => {
    await offers.open('?view=business');
    const anbu = page.locator('[data-shop-panel="11111111-1111-4111-8111-111111111111"]');
    const kumar = page.locator('[data-shop-panel="22222222-2222-4222-8222-222222222222"]');
    await expect(anbu.locator('.owner-line')).toContainText('owner.e2e@example.com');
    await expect(anbu.locator('.owner-line')).toContainText('✅ Owner signed in');
    await expect(kumar.locator('.owner-line')).toContainText('kumar.textiles@example.com');
    await expect(kumar.locator('.owner-line')).toContainText('⏳ Waiting for owner to sign in');
  });

  test('has Give pack, Big banner and QR grant tools; no owner payment prompts', async ({ page, offers }) => {
    await offers.open('?view=business');
    const anbu = page.locator('[data-shop-panel="11111111-1111-4111-8111-111111111111"]');
    await expect(anbu.locator('[data-grant]')).toBeVisible();
    await expect(anbu.locator('[data-banner]').first()).toBeVisible();
    await expect(anbu.locator('[data-grant-qr]')).toBeVisible();
    await expect(anbu.locator('.proof')).toHaveCount(0);
    await expect(anbu.locator('[data-qr-buy]')).toHaveCount(0);
  });
});
