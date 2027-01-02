// A small in-memory stand-in for the RightOffers API (/api/v1/offers/*) that behaves like the real server for each role:
// signed-out visitor, customer, shop owner and platform admin. Data comes from e2e/shared/fixtures.json.
// e2e/python/support/mock_api.py is the same logic in Python; keep both in step when an endpoint changes.
const fs = require('node:fs');
const path = require('node:path');

const FIXTURES = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../../shared/fixtures.json'), 'utf8'));
// 1x1 PNG for posters, menu pages and video covers.
const PIXEL = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64');
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SLUG = /^[a-z0-9]{6,16}$/;
const PIN = /^[1-9][0-9]{5}$/;

function resolveDates(value, now) {
  if (typeof value === 'string') {
    const match = /^@(days|hours):(-?\d+(?:\.\d+)?)$/.exec(value);
    return match ? new Date(now + Number(match[2]) * (match[1] === 'days' ? 86_400_000 : 3_600_000)).toISOString() : value;
  }
  if (Array.isArray(value)) return value.map((item) => resolveDates(item, now));
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, resolveDates(item, now)]));
  return value;
}
const pick = (object, keys) => Object.fromEntries(keys.map((key) => [key, object[key]]));
const brief = (shop) => pick(shop, ['slug', 'name', 'category', 'area', 'district', 'pincode', 'rating', 'rating_count']);
const validation = (msg) => ({ status: 422, json: { detail: [{ msg: `Value error, ${msg}` }] } });
const notFound = (detail = 'Not Found') => ({ status: 404, json: { detail } });

class MockApi {
  constructor() {
    const data = resolveDates(JSON.parse(JSON.stringify(FIXTURES)), Date.now());
    this.data = data;
    this.users = data.users;
    this.config = data.config;
    this.shops = data.shops;
    this.offers = data.offers.map((offer, index) => {
      const { shopKey, extraImages, ...card } = offer;
      const poster = `/api/v1/offers/posters/${offer.id}`;
      const images = [{ id: 'cover', url: poster, thumb_url: `${poster}?size=thumb` }];
      for (let i = 0; i < extraImages; i += 1) {
        const id = `eeeeeeee-0000-4000-8000-${String(index * 10 + i + 1).padStart(12, '0')}`;
        images.push({ id, url: `/api/v1/offers/offer-images/${id}`, thumb_url: `/api/v1/offers/offer-images/${id}?size=thumb` });
      }
      return { ...card, poster_url: poster, thumb_url: `${poster}?size=thumb`, images, shop: brief(this.shops[shopKey]), shopKey };
    });
    this.videos = data.videos.map(({ shopKey, ...video }) => ({ ...video, shop: brief(this.shops[shopKey]) }));
    this.votes = {}; // `${userId}:${offerId}` -> -1/0/1
    this.counter = 0;
    this.requests = []; // every API call: { method, path, query, body, role }
    this.unhandled = [];
    this.overrides = []; // [{ method, path (string|RegExp), respond(request) }]
    this.ownerShops = {
      owner: [this.ownerShop('anbu', { owner_email: null })],
      admin: [this.ownerShop('anbu', { owner_email: this.users.owner.email, claimed: true }),
        this.ownerShop('kumar', { owner_email: 'kumar.textiles@example.com', claimed: false, ever_paid: false })],
      customer: [],
    };
  }

  // ---------- builders ----------
  newId() { this.counter += 1; return `f0000000-0000-4000-8000-${String(this.counter).padStart(12, '0')}`; }
  card(offer) { const { shopKey, ...card } = offer; return card; }
  likeCount(offer) {
    const mine = Object.entries(this.votes).filter(([key, value]) => key.endsWith(`:${offer.id}`) && value === 1).length;
    return offer.like_count + mine;
  }
  publicShop(key) {
    const shop = this.shops[key];
    return { ...shop, offer_count: this.offers.filter((offer) => offer.shopKey === key).length };
  }
  ownerShop(key, extra = {}) {
    const { plan_active, cover_url, offer_count, ...shop } = this.shops[key];
    const offers = this.offers.filter((offer) => offer.shopKey === key).map((offer) => ({
      ...this.card(offer), status: 'active', hidden_reason: null, live: true, view_count: 20, share_count: 1, click_count: 5,
      boosted_until: null, pack_id: 'a1000000-0000-4000-8000-000000000001', banners: [], paused: false, max_end_date: null,
    }));
    return { ...shop, ...structuredClone(this.data.ownerShopExtras), offers, menu: key === 'anbu' ? this.data.menu : [], ...extra };
  }
  waSession(mobile) {
    const customer = this.users.customer;
    return { access_token: customer.token, refresh_token: 'e2e-refresh-customer-000000', token_type: 'bearer', expires_in: 3600,
      expires_at: 4102444800, user: { id: customer.id, phone: `+91${mobile}`, phone_confirmed_at: '2027-01-01T00:00:00Z', email: '' } };
  }

  // The chat assistant (POST /offers/bot): help for greetings, a shop for "menu …", otherwise the first offers.
  botReply(text, pincode) {
    const buttons = (ids) => ids.map((id) => ({ id, title: { offers: '🔥 Offers near me', deals: '🏷️ Best deals', shops: '🏪 Find a shop', help: '❓ Help' }[id] }));
    const words = text.trim().toLowerCase();
    if (!words || ['hi', 'hello', 'help', 'menu'].includes(words)) {
      return { text: '👋 Welcome to RightOffers — today\'s offers from shops near you.', buttons: buttons(['offers', 'deals', 'shops']), offers: [], links: [], pincode };
    }
    if (words.startsWith('menu ')) {
      const shop = this.shops.anbu;
      return { text: '🏪 Shops found', buttons: buttons(['offers', 'help']), offers: [], links: [{ title: shop.name, url: `https://rightoffers.in/s/${shop.slug}` }], pincode };
    }
    const offers = this.offers.slice(0, 2).map((offer) => ({ slug: offer.slug, title: offer.title, shop: offer.shop.name, area: offer.shop.area,
      deal: offer.deal_type === 'combo' ? 'Combo' : `${offer.discount_pct || ''}% off`, deal_auto: Boolean(offer.deal_auto), ends: '7 Jan',
      thumb_url: offer.thumb_url, url: `https://rightoffers.in/o/${offer.slug}` }));
    return { text: '🔥 Top offers\n\n1. …', buttons: buttons(['deals', 'shops', 'help']), offers, links: [], pincode };
  }

  roleFor(token) {
    if (!token) return 'visitor';
    const entry = Object.entries(this.users).find(([, user]) => user.token === token);
    return entry ? entry[0] : 'invalid';
  }

  /** Let one test replace a response: api.override('GET', '/offers/shops', () => ({ status: 500, json: {...} })). */
  override(method, pathPattern, respond) { this.overrides.unshift({ method, path: pathPattern, respond }); }
  calls(method, pathPattern) {
    return this.requests.filter((call) => call.method === method
      && (pathPattern instanceof RegExp ? pathPattern.test(call.path) : call.path === pathPattern));
  }

  // ---------- request handling ----------
  /** request = { method, path (after /api/v1), query (URLSearchParams), body (parsed JSON or null), token } */
  handle(request) {
    const role = this.roleFor(request.token);
    this.requests.push({ method: request.method, path: request.path, query: Object.fromEntries(request.query), body: request.body, role });
    for (const item of this.overrides) {
      const matches = item.path instanceof RegExp ? item.path.test(request.path) : item.path === request.path;
      if (item.method === request.method && matches) return item.respond(request, role);
    }
    const result = this.route(request, role);
    if (!result) { this.unhandled.push(`${request.method} ${request.path}`); return notFound(); }
    return result;
  }

  route({ method, path: p, query, body }, role) {
    const signedIn = ['customer', 'owner', 'admin'].includes(role);
    const needAuth = () => (signedIn ? null : { status: 401, json: { detail: role === 'invalid' ? 'Invalid or expired access token' : 'Bearer token required' } });
    const image = { status: 200, bytes: PIXEL, contentType: 'image/png' };
    let m;

    if (method === 'GET' && p === '/auth/provider-config') return { status: 200, json: this.data.providerConfig };
    // RightConnect's own WhatsApp sign-in (code 123456 works; the session belongs to the e2e customer).
    if (method === 'GET' && p === '/auth/whatsapp/me') return needAuth() || { status: 200, json: { mobile: null } };
    if (method === 'POST' && p === '/auth/whatsapp/code') {
      if (!/^[6-9]\d{9}$/.test(String(body?.mobile || ''))) return validation('Enter your 10-digit WhatsApp number (starts with 6, 7, 8 or 9).');
      if (body.purpose === 'verify' && !signedIn) return needAuth();
      return { status: 204 };
    }
    if (method === 'POST' && p === '/auth/whatsapp/verify') {
      if (body?.code !== '123456') return { status: 400, json: { detail: 'That code is wrong. Check WhatsApp and try again.' } };
      if (body.purpose === 'verify') return needAuth() || { status: 200, json: { mobile: body.mobile } };
      return { status: 200, json: this.waSession(body.mobile) };
    }
    if (method === 'POST' && p === '/auth/session/refresh') {
      if (body?.refresh_token !== 'e2e-refresh-customer-000000') return { status: 401, json: { detail: 'Please sign in again.' } };
      return { status: 200, json: this.waSession('9876543210') };
    }
    if (method === 'POST' && p === '/auth/session/logout') return { status: 204 };
    if (method === 'GET' && p === '/locations/search') return { status: 200, json: this.data.places };
    if (method === 'GET' && (m = /^\/locations\/(\d+)$/.exec(p))) return { status: 200, json: this.data.places.filter((place) => place.pincode === m[1]) };

    if (method === 'GET' && /^\/offers\/(posters|offer-images|video-covers|menu)\/[^/]+$/.test(p)) return image;
    if (method === 'POST' && (p === '/offers/events' || /^\/offers\/shops\/[^/]+\/events$/.test(p) || /^\/offers\/videos\/[^/]+\/(play|share)$/.test(p))) return { status: 204 };

    if (method === 'POST' && p === '/offers/bot') return { status: 200, json: this.botReply(String(body?.text || ''), body?.pincode || null) };
    if (method === 'GET' && p === '/offers/config') return { status: 200, json: this.config };
    if (method === 'GET' && p === '/offers') {
      const near = query.get('near');
      if (near && !PIN.test(near)) return validation('near must be a PIN code');
      const q = (query.get('q') || '').toLowerCase();
      const category = query.get('category');
      let list = this.offers.filter((offer) => (!category || this.shops[offer.shopKey].category === category)
        && (!q || `${offer.title} ${offer.details} ${offer.shop.name}`.toLowerCase().includes(q)));
      if (query.get('tab') === 'ending') list = list.filter((offer) => new Date(offer.ends_at) - Date.now() < 3 * 86_400_000);
      if (query.get('tab') === 'festival') list = list.filter((offer) => offer.festival);
      const deal = query.get('deal');
      if (deal && !['bogo', 'b2g1', 'buy_get', 'percent', 'flat', 'combo', 'free_gift', 'special_price'].includes(deal)) return validation('Unknown deal type');
      if (deal) list = list.filter((offer) => offer.deal_type === deal);
      const minDiscount = Number(query.get('min_discount') || 0);
      if (minDiscount) list = list.filter((offer) => (offer.discount_pct || 0) >= minDiscount);
      const page = Number(query.get('page') || 1);
      const size = Number(query.get('page_size') || 12);
      const results = list.slice((page - 1) * size, page * size).map((offer) => ({ ...this.card(offer), like_count: this.likeCount(offer) }));
      return { status: 200, json: { results, total: list.length, page, page_size: size } };
    }
    if (method === 'GET' && p === '/offers/spotlight') return { status: 200, json: { results: [{ ...this.card(this.offers[0]), sponsored: true }] } };
    if (method === 'GET' && p === '/offers/videos') return { status: 200, json: { results: this.videos, total: this.videos.length, page: 1, page_size: 12 } };
    if (method === 'GET' && (m = /^\/offers\/videos\/([^/]+)$/.exec(p))) {
      const video = this.videos.find((item) => item.id === m[1]);
      return video ? { status: 200, json: video } : notFound('Video not found');
    }
    if (method === 'GET' && (m = /^\/offers\/o\/([^/]+)$/.exec(p))) {
      const offer = this.offers.find((item) => item.slug === m[1]);
      if (!SLUG.test(m[1])) return validation('bad slug');
      return offer ? { status: 200, json: { ...this.card(offer), shop_detail: this.publicShop(offer.shopKey) } } : notFound('This offer has ended or was removed.');
    }
    if (method === 'GET' && p === '/offers/shops') {
      const q = (query.get('q') || '').toLowerCase();
      const category = query.get('category');
      const minRating = Number(query.get('min_rating') || 0);
      const list = Object.keys(this.shops).filter((key) => (!category || this.shops[key].category === category)
        && (!q || this.shops[key].name.toLowerCase().includes(q)) && (!minRating || (this.shops[key].rating || 0) >= minRating))
        .map((key) => this.publicShop(key));
      return { status: 200, json: { results: list, total: list.length, page: 1, page_size: Number(query.get('page_size') || 12) } };
    }
    if (method === 'GET' && (m = /^\/offers\/shops\/([^/]+)$/.exec(p))) {
      const key = Object.keys(this.shops).find((item) => this.shops[item].slug === m[1]);
      if (!key) return notFound('Shop not found');
      return { status: 200, json: { ...this.publicShop(key), offers: this.offers.filter((offer) => offer.shopKey === key).map((offer) => this.card(offer)),
        menu: key === 'anbu' ? this.data.menu : [], videos: this.videos.filter((video) => video.shop.slug === m[1]), loyalty: null } };
    }
    if (method === 'GET' && (m = /^\/offers\/qr\/([^/]+)$/.exec(p))) {
      const { shopKey, ...qr } = this.data.qr;
      const shop = this.shops[shopKey];
      if (m[1] !== shop.slug) return notFound('This QR code is not active.');
      return { status: 200, json: { ...brief(shop), ...pick(shop, ['about', 'phone', 'whatsapp', 'address', 'maps_url', 'order_url']),
        menu: this.data.menu, offer_count: this.publicShop(shopKey).offer_count, ...qr } };
    }
    if (method === 'POST' && (m = /^\/offers\/qr\/([^/]+)\/reviews$/.exec(p))) {
      if (!body || !Number.isInteger(body.rating) || body.rating < 1 || body.rating > 5) return validation('rating must be 1-5');
      if (body.mobile && !/^[6-9]\d{9}$/.test(String(body.mobile).replace(/^(\+?91|0)/, ''))) return validation('Enter a valid 10-digit mobile number.');
      return { status: 201, json: { ok: true, google_review_url: null, draw_entered: false, bill_no: null, draw_ends_at: null, contact_saved: Boolean(body.mobile && body.consent) } };
    }

    // ---------- signed-in visitors ----------
    if (method === 'GET' && p === '/offers/votes') {
      const denied = needAuth(); if (denied) return denied;
      const ids = (query.get('ids') || '').split(',').filter(Boolean);
      const user = this.users[role].id;
      return { status: 200, json: Object.fromEntries(ids.filter((id) => this.votes[`${user}:${id}`]).map((id) => [id, this.votes[`${user}:${id}`]])) };
    }
    if (method === 'PUT' && (m = /^\/offers\/([^/]+)\/vote$/.exec(p))) {
      const denied = needAuth(); if (denied) return denied;
      if (!UUID.test(m[1])) return validation('bad id');
      if (![-1, 0, 1].includes(body?.value)) return validation('value must be -1, 0 or 1');
      const offer = this.offers.find((item) => item.id === m[1]);
      if (!offer) return notFound('This offer has ended or was removed.');
      this.votes[`${this.users[role].id}:${offer.id}`] = body.value;
      return { status: 200, json: { value: body.value, like_count: this.likeCount(offer) } };
    }
    if (method === 'POST' && /^\/offers\/[^/]+\/report$/.test(p)) {
      const denied = needAuth(); if (denied) return denied;
      if (!['adult', 'abusive', 'fake', 'wrong_info', 'other'].includes(body?.reason)) return validation('bad reason');
      return { status: 204 };
    }
    if (method === 'GET' && p === '/offers/video-likes') { const denied = needAuth(); return denied || { status: 200, json: [] }; }
    if (method === 'PUT' && /^\/offers\/videos\/[^/]+\/like$/.test(p)) { const denied = needAuth(); return denied || { status: 200, json: { liked: Boolean(body?.liked), like_count: 5 } }; }
    if (method === 'PUT' && p === '/offers/member') { const denied = needAuth(); return denied || { status: 200, json: { phone: body?.phone || null } }; }
    if (method === 'GET' && p === '/offers/loyalty/cards') { const denied = needAuth(); return denied || { status: 200, json: [] }; }

    // ---------- shop owners and admins ----------
    if (p.startsWith('/offers/owner')) {
      const denied = needAuth(); if (denied) return denied;
      const shops = this.ownerShops[role];
      const isAdmin = role === 'admin';
      const findShop = (id) => shops.find((shop) => shop.id === id);
      if (method === 'GET' && p === '/offers/owner') {
        const q = (query.get('q') || '').toLowerCase();
        const list = q ? shops.filter((shop) => [shop.name, shop.owner_email, shop.phone, shop.pincode, shop.slug].join(' ').toLowerCase().includes(q)) : shops;
        return { status: 200, json: { shops: list, pricing: this.config, member_phone: null, is_admin: isAdmin, claimed: 0 } };
      }
      if (method === 'POST' && p === '/offers/owner/shops') {
        if (!body || String(body.name || '').trim().length < 2) return validation('Shop name is too short');
        if (!/^(\+?91|0)?[6-9]\d{9}$/.test(String(body.phone || '').replace(/[\s-]/g, ''))) return validation('Enter a valid phone number');
        if (String(body.address || '').trim().length < 4) return validation('Address is too short');
        if (!PIN.test(body.pincode || '')) return validation('PIN code must be 6 digits');
        const shop = { ...structuredClone(this.data.ownerShopExtras), ...body, id: this.newId(), slug: `newshop${this.counter}`, status: 'active', admin_note: null,
          owner_email: isAdmin ? body.owner_email || null : null, claimed: !isAdmin || !body.owner_email, ever_paid: false,
          free_used: 0, free_left: this.config.free_publishes, free_running: false, view_count: 0, call_count: 0, whatsapp_count: 0,
          maps_count: 0, share_count: 0, scan_count: 0, menu_allowed: false, offers: [], menu: [], videos: [], packs: [] };
        shops.push(shop);
        return { status: 201, json: shop };
      }
      if (method === 'PUT' && (m = /^\/offers\/owner\/shops\/([^/]+)$/.exec(p))) {
        const shop = findShop(m[1]);
        if (!shop) return notFound('Shop not found');
        Object.assign(shop, body, { id: shop.id, slug: shop.slug });
        return { status: 200, json: shop };
      }
      if (method === 'GET' && (m = /^\/offers\/owner\/shops\/([^/]+)\/analytics$/.exec(p))) {
        if (!findShop(m[1])) return notFound('Shop not found');
        const days = Number(query.get('days') || 30);
        if (![7, 30, 90].includes(days)) return validation('days must be 7, 30 or 90');
        return { status: 200, json: { ...structuredClone(this.data.shopAnalytics), days } };
      }
      if (method === 'PUT' && (m = /^\/offers\/owner\/offers\/([^/]+)\/today$/.exec(p))) {
        const shop = shops.find((item) => item.offers.some((offer) => offer.id === m[1]));
        if (!shop) return notFound('Offer not found');
        const offer = shop.offers.find((item) => item.id === m[1]);
        offer.live_state = body.status === 'live' ? 'live' : body.status;
        return { status: 200, json: shop };
      }
      if (method === 'POST' && (m = /^\/offers\/owner\/shops\/([^/]+)\/packs\/grant$/.exec(p))) {
        if (!isAdmin) return { status: 403, json: { detail: 'Only RightConnect admins can do this.' } };
        const shop = findShop(m[1]);
        if (!shop) return notFound('Shop not found');
        if (!Number.isInteger(body?.amount_paise) || body.amount_paise < 0) return validation('amount_paise must be 0 or more');
        const days = body.days || this.config.pack_days;
        shop.packs.push({ id: this.newId(), kind: body.kind || 'posters', source: 'admin', video_slots: body.video_slots ?? this.config.pack_videos,
          note: body.note || null, slots: body.slots ?? this.config.pack_posters, used: 0, days, amount_paise: body.amount_paise,
          paid_at: new Date().toISOString(), expires_at: new Date(Date.now() + days * 86_400_000).toISOString(), offer_id: null });
        shop.free_slots += body.slots ?? this.config.pack_posters;
        shop.ever_paid = true;
        return { status: 201, json: shop };
      }
    }
    return null;
  }
}

module.exports = { MockApi, FIXTURES, PIXEL };
