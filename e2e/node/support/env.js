// Settings for every test run, all from environment variables (see e2e/README.md).
const flag = (name) => ['1', 'true', 'yes'].includes(String(process.env[name] || '').toLowerCase());

const STATIC_PORT = Number(process.env.E2E_STATIC_PORT || 4173);
const LIVE_BASE_URL = (process.env.LIVE_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const PRODUCTION_HOSTS = ['rightconnect.app', 'www.rightconnect.app', 'rightoffers.in', 'www.rightoffers.in'];

module.exports = {
  STATIC_PORT,
  MOCK_BASE_URL: `http://127.0.0.1:${STATIC_PORT}`,
  LIVE_BASE_URL,
  isProduction: PRODUCTION_HOSTS.includes(new URL(LIVE_BASE_URL).hostname),
  // Rate-limit tests send bursts that get your IP banned for 15 minutes; never point them at production.
  rateLimitTests: flag('E2E_RATE_LIMIT_TESTS'),
};
