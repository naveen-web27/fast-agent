// Shared helpers for the Node.js scripts: lead CSV storage, phone normalisation, browser launch.
// Same CSV columns and data/ folder as the Python version, so both can be mixed.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

export const HERE = path.dirname(fileURLToPath(import.meta.url));
export const DATA_DIR = path.join(HERE, 'data');
export const LEADS_CSV = path.join(DATA_DIR, 'leads.csv');
export const OPT_OUT_TXT = path.join(DATA_DIR, 'opt_out.txt');
export const WA_PROFILE_DIR = path.join(DATA_DIR, 'wa-profile');

export const FIELDS = [
  'phone', 'name', 'category', 'search_category', 'address', 'area', 'pincode',
  'pincode_match', 'rating', 'reviews', 'website', 'maps_url', 'place_id',
  'is_mobile', 'hot_lead', 'found_at', 'status', 'variant', 'sent_at', 'notes',
];
export const NEW_STATUSES = new Set(['', 'new']);

// Shop groups for --categories (same as common.py). Each word is a Google Maps search ("<word> near <pincode>").
// Mix group names and your own words: --categories "food,textile,saree shop". "all" = every group.
export const CATEGORY_GROUPS = {
  food: ['restaurant', 'biryani hotel', 'bakery', 'sweet shop', 'tea shop', 'juice shop',
    'ice cream shop', 'fast food', 'mess', 'caterers'],
  textile: ['textile shop', 'saree shop', 'readymade showroom', 'kids wear shop', 'mens wear shop'],
  mobile: ['mobile shop', 'electronics shop', 'computer shop'],
  grocery: ['supermarket', 'grocery store', 'departmental store', 'fruit shop'],
  beauty: ['beauty parlour', 'salon', 'bridal makeup'],
  jewellery: ['jewellery shop', 'fancy store', 'gift shop'],
  home: ['furniture shop', 'hardware shop', 'electrical shop', 'paint shop'],
  others: ['footwear shop', 'optical shop', 'stationery shop', 'bike showroom'],
};
export const DEFAULT_CATEGORIES = 'food';

/** 'food,saree shop' -> search words. null = no filter ('all' when sending). */
export function expandCategories(text) {
  const words = [];
  for (const part of String(text || '').split(',').map((p) => p.trim().toLowerCase()).filter(Boolean)) {
    if (part === 'all') return null;
    words.push(...(CATEGORY_GROUPS[part] || [part]));
  }
  return [...new Set(words)];
}

export const allCategoryWords = () => [...new Set(Object.values(CATEGORY_GROUPS).flat())];

/** True if the lead was found with one of these search words or its Google category contains one. */
export function leadMatches(lead, words) {
  if (words === null) return true;
  const searched = (lead.search_category || '').toLowerCase();
  const googleCat = (lead.category || '').toLowerCase();
  return words.some((w) => w === searched || googleCat.includes(w) || searched.includes(w));
}

export function categoriesHelp() {
  return [
    'Category groups (use the group name, your own words, or both, comma-separated):',
    ...Object.entries(CATEGORY_GROUPS).map(([name, words]) => `  ${name.padEnd(10)} ${words.join(', ')}`),
    `  ${'all'.padEnd(10)} every group above`,
    `Default: ${DEFAULT_CATEGORIES}`,
  ].join('\n');
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const rand = (min, max) => min + Math.random() * (max - min);

const pad = (n) => String(n).padStart(2, '0');
export function now() {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}
export const today = () => now().slice(0, 10);

export const emptyLead = () => Object.fromEntries(FIELDS.map((f) => [f, '']));

/** Returns [phoneForWhatsApp, isMobile]. Indian mobiles become 91XXXXXXXXXX. */
export function normalizePhone(raw) {
  let digits = String(raw || '').replace(/\D/g, '');
  if (digits.startsWith('0091')) digits = digits.slice(2);
  let local;
  if (digits.length === 12 && digits.startsWith('91')) local = digits.slice(2);
  else if (digits.length === 11 && digits.startsWith('0')) local = digits.slice(1);
  else if (digits.length === 10) local = digits;
  else return [digits, false];
  if ('6789'.includes(local[0])) return ['91' + local, true];
  // Landline with STD code (e.g. 04287 xxxxxx): usually not on WhatsApp.
  return ['0' + local, false];
}

export const leadKey = (row) => row.phone || row.place_id || row.maps_url || '';

function parseCsv(text) {
  const rows = [];
  let row = [], field = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  return rows.filter((r) => r.some((v) => v !== ''));
}

const csvCell = (v) => {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export function loadLeads(file = LEADS_CSV) {
  if (!fs.existsSync(file)) return [];
  const [header, ...rows] = parseCsv(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
  if (!header) return [];
  return rows.map((r) => Object.fromEntries(FIELDS.map((f) => [f, r[header.indexOf(f)] ?? ''])));
}

export function saveLeads(rows, file = LEADS_CSV) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const lines = [FIELDS.join(','), ...rows.map((r) => FIELDS.map((f) => csvCell(r[f])).join(','))];
  const tmp = file + '.tmp';
  // BOM so Excel on Windows shows Tamil names correctly (the Python version does the same).
  fs.writeFileSync(tmp, '\uFEFF' + lines.join('\r\n') + '\r\n', 'utf8');
  fs.renameSync(tmp, file);
}

export function loadOptOut(file = OPT_OUT_TXT) {
  if (!fs.existsSync(file)) return new Set();
  return new Set(
    fs.readFileSync(file, 'utf8').split(/\r?\n/)
      .map((l) => l.split('#')[0].trim()).filter(Boolean)
      .map((l) => normalizePhone(l)[0]),
  );
}

export function addOptOut(phone, file = OPT_OUT_TXT) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.appendFileSync(file, `${phone}  # ${now()}\n`);
}

/** Prefer the installed Google Chrome; fall back to Playwright's Chromium. */
export async function launchBrowser(headless) {
  try {
    return await chromium.launch({ channel: 'chrome', headless });
  } catch {
    return chromium.launch({ headless });
  }
}

/** Browser profile kept on disk so the WhatsApp Web login survives between runs. */
export async function launchPersistent(userDataDir, headless = false) {
  fs.mkdirSync(userDataDir, { recursive: true });
  const opts = { headless, viewport: { width: 1280, height: 860 }, locale: 'en-IN' };
  try {
    return await chromium.launchPersistentContext(userDataDir, { channel: 'chrome', ...opts });
  } catch {
    return chromium.launchPersistentContext(userDataDir, opts);
  }
}
