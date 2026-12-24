#!/usr/bin/env node
// Find local shops for a PIN code on Google Maps and save them to data/leads.csv.
//
//   node find_leads.mjs 637101                          food shops (default)
//   node find_leads.mjs 637101 --categories textile     one group
//   node find_leads.mjs 637101 --categories "food,textile,saree shop" --max-per-category 30
//   node find_leads.mjs --list-categories               show all groups
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import {
  DEFAULT_CATEGORIES, LEADS_CSV, allCategoryWords, categoriesHelp, emptyLead, expandCategories, launchBrowser, leadKey, loadLeads, normalizePhone, now, rand, saveLeads, sleep,
} from './lib.mjs';

const placeId = (url) => url.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/)?.[1] || url.split('?')[0];
const withHl = (url) => url + (url.includes('?') ? '&' : '?') + 'hl=en';

/** Scroll the results panel until enough places are loaded or the list ends. */
async function collectPlaceLinks(page, maxResults) {
  try {
    await page.waitForSelector('div[role="feed"]', { timeout: 15000 });
  } catch {
    // Google opened a single place directly instead of a list.
    return page.url().includes('/maps/place/') ? [page.url()] : [];
  }
  const feed = page.locator('div[role="feed"]');
  let links = [], last = 0, stale = 0;
  for (;;) {
    links = await page.$$eval('div[role="feed"] a[href*="/maps/place/"]', (as) => as.map((a) => a.href));
    if (links.length >= maxResults || (await page.locator('text=reached the end of the list').count())) break;
    stale = links.length === last ? stale + 1 : 0;
    if (stale >= 4) break;
    last = links.length;
    await feed.evaluate((el) => el.scrollBy(0, el.scrollHeight));
    await page.waitForTimeout(rand(1200, 2200));
  }
  return [...new Set(links)].slice(0, maxResults);
}

async function extractPlace(page) {
  await page.waitForSelector('h1', { timeout: 15000 });
  await page.waitForTimeout(rand(1200, 2000));
  return page.evaluate(() => {
    const q = (s) => document.querySelector(s);
    const attr = (s, a) => (q(s)?.getAttribute(a) || '').trim();
    let rating = '', reviews = '';
    const m = (q('div.F7nice')?.innerText || '').match(/([0-9][.,][0-9])\s*\(([0-9.,]+)\)/);
    if (m) { rating = m[1].replace(',', '.'); reviews = m[2].replace(/[.,]/g, ''); }
    return {
      name: (q('h1')?.textContent || '').trim(),
      phone: attr('button[data-item-id^="phone:tel:"]', 'data-item-id').replace('phone:tel:', ''),
      address: attr('button[data-item-id="address"]', 'aria-label').replace(/^Address:\s*/, ''),
      website: attr('a[data-item-id="authority"]', 'href'),
      category: (q('button[jsaction*="category"]')?.textContent || '').trim(),
      rating, reviews,
    };
  });
}

/** '..., Arasiramani, Tamil Nadu 637101' -> 'Arasiramani'. */
export function areaFromAddress(address) {
  const parts = address.split(',').map((p) => p.trim()).filter(Boolean);
  for (let i = 1; i < parts.length; i++) {
    if (/\b\d{6}\b/.test(parts[i]) || parts[i].includes('Tamil Nadu')) return parts[i - 1];
  }
  return parts.length >= 2 ? parts[parts.length - 2] : '';
}

function merge(rows, lead) {
  const key = leadKey(lead);
  if (rows.some((r) => leadKey(r) === key || (lead.place_id && r.place_id === lead.place_id))) return false;
  rows.push(lead);
  return true;
}

async function main() {
  const { values: args, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      categories: { type: 'string' },
      category: { type: 'string' },
      'list-categories': { type: 'boolean', default: false },
      'max-per-category': { type: 'string', default: '40' },
      'hot-reviews': { type: 'string', default: '20' },
      'keep-no-phone': { type: 'boolean', default: false },
      headless: { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h', default: false },
    },
  });
  if (args['list-categories']) { console.log(categoriesHelp()); return; }
  if (args.help || !positionals[0]) {
    console.log(`Usage: node find_leads.mjs <pincode> [--categories food,textile] [--max-per-category 40]
       [--hot-reviews 20] [--keep-no-phone] [--headless] [--list-categories]
Default categories: ${DEFAULT_CATEGORIES}`);
    process.exit(args.help ? 0 : 1);
  }

  const pincode = positionals[0].trim();
  const categoryText = args.categories ?? args.category ?? DEFAULT_CATEGORIES;
  const expanded = expandCategories(categoryText);
  const categories = expanded && expanded.length ? expanded : allCategoryWords();
  console.log(`Categories (${categoryText}): ${categories.join(', ')}`);
  const maxPer = Number(args['max-per-category']);
  const hotReviews = Number(args['hot-reviews']);
  const rows = loadLeads();
  const known = new Set(rows.map((r) => r.place_id).filter(Boolean));
  let addedTotal = 0;

  const browser = await launchBrowser(args.headless);
  const ctx = await browser.newContext({ locale: 'en-IN', viewport: { width: 1280, height: 900 } });
  const search = await ctx.newPage();
  const detail = await ctx.newPage();

  for (const cat of categories) {
    console.log(`\n🔎 ${cat} near ${pincode}`);
    let links;
    try {
      await search.goto(`https://www.google.com/maps/search/${encodeURIComponent(`${cat} near ${pincode}`)}?hl=en`,
        { waitUntil: 'domcontentloaded', timeout: 45000 });
      links = await collectPlaceLinks(search, maxPer);
    } catch (e) {
      console.log(`   ⚠️  search failed: ${e.message}`);
      continue;
    }
    console.log(`   ${links.length} places listed`);

    let added = 0;
    for (const link of links) {
      const pid = placeId(link);
      if (known.has(pid)) continue;
      known.add(pid);
      let info;
      try {
        await detail.goto(withHl(link), { waitUntil: 'domcontentloaded', timeout: 45000 });
        info = await extractPlace(detail);
      } catch (e) {
        console.log(`   ⚠️  skipped a place: ${e.name}`);
        continue;
      }
      if (!info.phone && !args['keep-no-phone']) continue;
      const [phone, isMobile] = normalizePhone(info.phone);
      const lead = {
        ...emptyLead(),
        phone,
        name: info.name,
        category: info.category,
        search_category: cat,
        address: info.address,
        area: areaFromAddress(info.address),
        pincode,
        pincode_match: info.address.includes(pincode) ? 'yes' : 'no',
        rating: info.rating,
        reviews: info.reviews,
        website: info.website,
        maps_url: link.split('?')[0],
        place_id: pid,
        is_mobile: isMobile ? 'yes' : 'no',
        hot_lead: !info.website || Number(info.reviews || 0) < hotReviews ? 'yes' : 'no',
        found_at: now(),
        status: 'new',
      };
      if (merge(rows, lead)) {
        added++;
        console.log(`   + ${isMobile ? '📱' : '☎️ '} ${lead.name.slice(0, 40).padEnd(40)} ${phone}  ${lead.area}`);
      }
      await sleep(rand(800, 2000));
    }

    saveLeads(rows);
    addedTotal += added;
    console.log(`   saved ${added} new leads`);
    await sleep(rand(2000, 4000));
  }

  await browser.close();
  const mobiles = rows.filter((r) => r.is_mobile === 'yes' && r.pincode === pincode).length;
  console.log(`\n✅ Done. ${addedTotal} new leads → ${LEADS_CSV}`);
  console.log(`   ${mobiles} mobile numbers for ${pincode} ready for WhatsApp.`);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  main().catch((e) => { console.error(e); process.exit(1); });
}
