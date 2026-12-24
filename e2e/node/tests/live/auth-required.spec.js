// LIVE: owner, admin and customer-only endpoints refuse calls without a valid Supabase token.
// Nothing is changed: every call is rejected before it reaches the database.
const { test, expect } = require('@playwright/test');

const ID = '00000000-0000-4000-8000-000000000000';
const PROTECTED = [
  ['GET', '/offers/owner'],
  ['GET', `/offers/votes?ids=${ID}`],
  ['GET', `/offers/video-likes?ids=${ID}`],
  ['GET', '/offers/loyalty/cards'],
  ['GET', `/offers/owner/shops/${ID}/reviews`],
  ['GET', `/offers/owner/shops/${ID}/contacts`],
  ['PUT', `/offers/${ID}/vote`, { value: 1 }],
  ['POST', `/offers/${ID}/report`, { reason: 'fake', note: '' }],
  ['PUT', '/offers/member', { phone: null }],
  ['POST', '/offers/owner/shops', {}],
  ['PUT', `/offers/owner/shops/${ID}`, {}],
  ['POST', `/offers/owner/shops/${ID}/packs/grant`, { amount_paise: 0 }],
  ['POST', '/offers/owner/packs/order', { shop_id: ID }],
  ['DELETE', `/offers/owner/offers/${ID}`],
  // Platform-admin moderation API (admin/offers.html).
  ['GET', '/admin/offers'],
  ['GET', '/admin/offers/summary'],
  ['POST', `/admin/offers/${ID}/status`, { status: 'hidden' }],
];

test.describe('Live · sign-in required', () => {
  for (const [method, path, data] of PROTECTED) {
    test(`${method} ${path.split('?')[0]} needs a token`, async ({ request }) => {
      const noToken = await request.fetch(`/api/v1${path}`, { method, data });
      expect(noToken.status()).toBe(401);
      const fakeToken = await request.fetch(`/api/v1${path}`, { method, data, headers: { Authorization: 'Bearer not-a-real-token' } });
      expect(fakeToken.status()).toBe(401);
      expect(await fakeToken.json()).toEqual({ detail: 'Invalid or expired access token' });
    });
  }
});
