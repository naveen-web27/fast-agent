// Before live tests: wake the server (Render free instances sleep and take ~30-60 s to start).
module.exports = async () => {
  const base = process.env.LIVE_BASE_URL;
  if (!base) return;
  const url = `${base.replace(/\/$/, '')}/api/v1/health`;
  const deadline = Date.now() + 120_000;
  let last = '';
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { headers: { 'User-Agent': 'Mozilla/5.0 (RightOffers-E2E warm-up)' }, signal: AbortSignal.timeout(90_000) });
      if (response.ok) return;
      last = `HTTP ${response.status}`;
    } catch (error) {
      last = error.message;
    }
    await new Promise((resolve) => setTimeout(resolve, 3_000));
  }
  throw new Error(`${url} did not answer within 2 minutes (${last}). Is LIVE_BASE_URL right and the server running?`);
};
