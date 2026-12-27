// RightOffers end-to-end tests. See e2e/README.md for how to run them.
const { defineConfig, devices } = require('@playwright/test');
const { MOCK_BASE_URL, LIVE_BASE_URL, STATIC_PORT } = require('./support/env');

// PW_CHANNEL=chrome uses the installed Google Chrome instead of Playwright's downloaded Chromium.
const channel = process.env.PW_CHANNEL || undefined;

module.exports = defineConfig({
  testDir: './tests',
  // Wakes a sleeping live server (Render free plan) before live tests; does nothing without LIVE_BASE_URL.
  globalSetup: require.resolve('./support/warm-up.js'),
  timeout: 30_000,
  expect: { timeout: 7_000 },
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: { trace: 'retain-on-failure', screenshot: 'only-on-failure', channel },
  projects: [
    // Role-based UI tests against the static frontend with a mocked API: fast, offline, safe to run anywhere.
    { name: 'desktop', testIgnore: /live\//, use: { ...devices['Desktop Chrome'], channel, baseURL: MOCK_BASE_URL } },
    // Most RightOffers visitors arrive from WhatsApp/Instagram ads on phones.
    { name: 'mobile', testIgnore: /live\//, use: { ...devices['Pixel 7'], channel, baseURL: MOCK_BASE_URL } },
    // Read-only checks against a real running server (local, dev or production), only when LIVE_BASE_URL is set.
    // Run them with --workers=1 (npm run test:live) to stay well under the server's per-IP write limit (60/min).
    ...(process.env.LIVE_BASE_URL ? [{ name: 'live', testMatch: /live\/.*\.spec\.js/,
      use: { channel, baseURL: LIVE_BASE_URL, userAgent: 'Mozilla/5.0 (RightOffers-E2E; +https://rightconnect.app) Playwright' } }] : []),
  ],
  webServer: {
    command: `node support/static-server.js ${STATIC_PORT}`,
    url: `${MOCK_BASE_URL}/pages/offers.html`,
    reuseExistingServer: !process.env.CI,
    timeout: 20_000,
  },
});
