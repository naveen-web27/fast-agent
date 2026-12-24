// RightOffers load test — no dependencies (Node 18+). Measures how many visitors per second a server handles.
//
//   TARGET=https://your-staging.onrender.com node e2e/load/load-test.mjs
//   TARGET=... STEPS=5,10,25,50,100 DURATION=20 node e2e/load/load-test.mjs
//   TARGET=... PATHS=/pages/offers.html,/api/v1/offers/config node e2e/load/load-test.mjs
//
// Read it right:
// - All requests come from your one IP, so the server's per-IP rate limit (300 API calls/min) answers 429 within
//   seconds. For capacity numbers, test a staging copy with RATE_LIMITS_ENABLED=false (never production).
// - Production is refused unless LOAD_ALLOW_PRODUCTION=1; even then keep STEPS tiny.
// - Each "visitor" opens the offers page the way a browser does (page, auth config, feed, banner, video strip).

const TARGET = (process.env.TARGET || 'http://127.0.0.1:8000').replace(/\/$/, '');
const STEPS = (process.env.STEPS || '5,10,25,50').split(',').map(Number).filter((n) => n > 0);
const DURATION = Number(process.env.DURATION || 15);
const PRODUCTION = ['rightconnect.app', 'www.rightconnect.app', 'rightoffers.in', 'www.rightoffers.in'];
const VISIT = [
  '/pages/offers.html',
  '/api/v1/auth/provider-config',
  '/api/v1/offers?tab=trending&page=1&page_size=12',
  '/api/v1/offers/spotlight',
  '/api/v1/offers/videos?page=1&page_size=24',
];
const PATHS = process.env.PATHS ? process.env.PATHS.split(',') : VISIT;
const USER_AGENT = 'Mozilla/5.0 (RightOffers-LoadTest)';

if (PRODUCTION.includes(new URL(TARGET).hostname) && process.env.LOAD_ALLOW_PRODUCTION !== '1') {
  console.error(`Refusing to load-test production (${TARGET}). Use a staging copy, or set LOAD_ALLOW_PRODUCTION=1 with tiny STEPS.`);
  process.exit(2);
}

const percentile = (sorted, p) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))] : 0);

async function visitor(stats, until) {
  while (Date.now() < until) {
    for (const path of PATHS) {
      if (Date.now() >= until) return;
      const started = performance.now();
      try {
        const response = await fetch(`${TARGET}${path}`, { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(15_000) });
        await response.arrayBuffer();
        stats.latencies.push(performance.now() - started);
        if (response.status === 429) stats.limited += 1;
        else if (response.status >= 500) stats.errors += 1;
        else if (!response.ok) stats.other += 1;
      } catch (_) {
        stats.failed += 1;
        // Don't spin when the server is down or refusing connections.
        await new Promise((resolve) => setTimeout(resolve, 200));
      }
    }
    stats.visits += 1;
  }
}

async function step(concurrency) {
  const stats = { latencies: [], limited: 0, errors: 0, other: 0, failed: 0, visits: 0 };
  const started = Date.now();
  const until = started + DURATION * 1000;
  await Promise.all(Array.from({ length: concurrency }, () => visitor(stats, until)));
  const seconds = (Date.now() - started) / 1000;
  const sorted = stats.latencies.sort((a, b) => a - b);
  const total = sorted.length + stats.failed;
  return {
    concurrency,
    'req/s': +(total / seconds).toFixed(1),
    'visits/s': +(stats.visits / seconds).toFixed(2),
    'p50 ms': Math.round(percentile(sorted, 50)),
    'p95 ms': Math.round(percentile(sorted, 95)),
    'p99 ms': Math.round(percentile(sorted, 99)),
    'limited 429': stats.limited,
    '5xx': stats.errors,
    'other 4xx': stats.other,
    'timeouts/network': stats.failed,
    'error %': total ? +((100 * (stats.errors + stats.failed)) / total).toFixed(1) : 0,
  };
}

console.log(`Load test ${TARGET} · ${DURATION}s per step · paths: ${PATHS.join(' ')}`);
const results = [];
for (const concurrency of STEPS) {
  const result = await step(concurrency);
  results.push(result);
  console.table([result]);
  if (result['error %'] > 20) { console.log('Stopping: more than 20% of requests failed.'); break; }
  if (result['limited 429'] > 0) console.log('Note: 429 = the per-IP rate limit, not server capacity (see the header of this file).');
}
console.log('\nSummary');
console.table(results);
const healthy = results.filter((r) => r['error %'] < 1 && r['p95 ms'] < 1500 && r['limited 429'] === 0);
if (healthy.length) {
  const best = healthy.at(-1);
  console.log(`Healthy up to ${best.concurrency} concurrent visitors ≈ ${best['visits/s']} page opens/s (${Math.round(best['visits/s'] * 60)}/min) with p95 ${best['p95 ms']} ms.`);
}
