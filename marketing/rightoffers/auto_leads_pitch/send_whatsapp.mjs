#!/usr/bin/env node
// Send the RightOffers pitch to shops in data/leads.csv through WhatsApp Web.
// Numbers do not need to be saved as contacts. First run: scan the QR code (WhatsApp → Linked devices).
//
//   node send_whatsapp.mjs --dry-run                    preview messages, sends nothing
//   node send_whatsapp.mjs --test-number 9198xxxxxxxx   send one sample to yourself
//   node send_whatsapp.mjs --pincode 637101 --limit 20  send for real
//   node send_whatsapp.mjs --check-replies              mark replied / STOP leads
//   node send_whatsapp.mjs --pincode 637101 --variant 4 always send message block 4
// If rightoffers_poster.png is in this folder, it is sent with every message (the message becomes the photo caption).
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import {
  DATA_DIR, DEFAULT_CATEGORIES, categoriesHelp, expandCategories, leadMatches, HERE, LEADS_CSV, NEW_STATUSES, WA_PROFILE_DIR, addOptOut, emptyLead, launchPersistent, loadLeads,
  loadOptOut, normalizePhone, now, rand, saveLeads, sleep, today,
} from './lib.mjs';

const LOGGED_IN = '#pane-side, div[aria-label="Chat list"], [data-icon="new-chat-outline"]';
const COMPOSE = 'footer div[contenteditable="true"][role="textbox"], footer div[contenteditable="true"]';
const SEND_BTN = 'button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]';
const ATTACH_BTN = 'button[title="Attach"], div[title="Attach"], button[aria-label="Attach"], '
  + 'span[data-icon="plus-rounded"], span[data-icon="plus"], span[data-icon="clip"]';
// "Photos & videos" accepts video too; the sticker input accepts only images, so prefer the video one.
const IMAGE_INPUTS = ['input[type="file"][accept*="video"]', 'input[type="file"][accept*="image"]'];
const CAPTION = 'div[contenteditable="true"][aria-label*="caption" i]';
const MEDIA_SEND_BTN = 'div[aria-label="Send"], button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]';
// Signs of an outgoing message. WhatsApp renames classes now and then, so any one growing counts.
const OUTGOING = [
  'div.message-out',
  '[data-id^="true_"]',
  'span[data-icon="msg-time"], span[data-icon="msg-check"], span[data-icon="msg-dblcheck"]',
];
const CAPTION_LIMIT = 1000; // WhatsApp allows 1024 characters in a photo caption
const DEFAULT_IMAGE = path.join(HERE, 'rightoffers_poster.png');
const IMAGE_EXTS = new Set(['.png', '.jpg', '.jpeg', '.webp']);

/** rightoffers_poster.png, also when Windows saved it as .png.png, .jpg or .PNG. */
function findDefaultImage() {
  if (fs.existsSync(DEFAULT_IMAGE)) return DEFAULT_IMAGE;
  const hit = fs.readdirSync(HERE).sort().find((f) => f.toLowerCase().startsWith('rightoffers_poster')
    && IMAGE_EXTS.has(path.extname(f).toLowerCase()) && fs.statSync(path.join(HERE, f)).isFile());
  return hit ? path.join(HERE, hit) : null;
}
const INVALID_TEXT = 'text=/phone number shared via url is invalid/i';
const STOP_RE = /\b(stop|unsubscribe|venda|vendaam|venam|vendam|no thanks)\b|வேண்டாம்|நிறுத்து/i;

export function loadTemplates(file) {
  const text = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter((l) => !l.trimStart().startsWith('#')).join('\n');
  return text.split('\n---\n').map((b) => b.trim()).filter(Boolean);
}

/** Drop SEO tails such as 'Sri Bakery - Best Cakes in Salem | Order now'. */
export const cleanName = (name) => (name.split(/\s+[|\-–]\s+/)[0] || name).trim();

/** variant 0 = pick a random block; otherwise use block number `variant` (1-based). */
export function render(templates, lead, sender, variant = 0) {
  const idx = variant ? variant - 1 : Math.floor(Math.random() * templates.length);
  const values = {
    shop_name: cleanName(lead.name || '') || 'Sir/Madam',
    area: lead.area || lead.pincode || 'unga ooru',
    category: lead.category || '',
    sender_name: sender,
  };
  return [idx + 1, templates[idx].replace(/\{(\w+)\}/g, (_, k) => values[k] ?? '')];
}

async function waitForLogin(page, timeoutS) {
  await page.goto('https://web.whatsapp.com/', { waitUntil: 'domcontentloaded' });
  if (/zscaler/i.test(await page.title())) {
    console.log('⚠️  Your company proxy (Zscaler) shows a warning page for WhatsApp. It is your decision: if your');
    console.log('   company allows it, click Continue in the Chrome window. Otherwise stop (Ctrl+C) and use a personal laptop.');
  }
  console.log('⏳ Waiting for WhatsApp Web. If a QR code shows, scan it: phone → WhatsApp → Linked devices.');
  await page.waitForSelector(LOGGED_IN, { timeout: timeoutS * 1000 });
  console.log('✅ WhatsApp Web is logged in.');
}

/** Open a chat by number. Returns 'ok' or 'invalid' (number not on WhatsApp). */
async function openChat(page, phone, text = '') {
  let url = `https://web.whatsapp.com/send?phone=${phone}`;
  if (text) url += `&text=${encodeURIComponent(text)}`;
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  const deadline = Date.now() + 90000;
  while (Date.now() < deadline) {
    if (await page.locator(INVALID_TEXT).count()) {
      const ok = page.locator('div[role="dialog"] button, [data-animate-modal-popup] button').first();
      if (await ok.count()) await ok.click();
      return 'invalid';
    }
    if (await page.locator(COMPOSE).count()) return 'ok';
    await page.waitForTimeout(700);
  }
  throw new Error('chat did not open in 90 s');
}

const outgoingCounts = (page) => Promise.all(OUTGOING.map((sel) => page.locator(sel).count()));

async function grew(page, before) {
  const counts = await outgoingCounts(page);
  return counts.some((n, i) => n > before[i]);
}

const composeText = (page) => page.evaluate(
  (sel) => { const els = document.querySelectorAll(sel); return els.length ? els[els.length - 1].innerText.trim() : ''; },
  COMPOSE,
);

async function pressEnter(page, boxSelector) {
  try {
    await page.locator(boxSelector).last().press('Enter', { timeout: 5000 });
  } catch {
    await page.keyboard.press('Enter');
  }
}

/** Click a *visible* Send button (WhatsApp keeps hidden/covered copies); otherwise press Enter in the box. */
async function clickSend(page, buttonSelector, boxSelector) {
  const buttons = page.locator(buttonSelector);
  for (let i = (await buttons.count()) - 1; i >= 0; i--) {
    const btn = buttons.nth(i);
    try {
      if (await btn.isVisible()) {
        await btn.click({ timeout: 3000 });
        return;
      }
    } catch { /* hidden or covered: try the next one */ }
  }
  await pressEnter(page, boxSelector);
}

/** Send the text already typed in the chat box. true = confirmed in the chat, false = box emptied but not confirmed. */
export async function sendPrefilled(page) {
  const deadline = Date.now() + 15000;
  while (!(await composeText(page))) {
    if (Date.now() > deadline) throw new Error('message text did not load into the chat box');
    await page.waitForTimeout(500);
  }
  await page.waitForTimeout(rand(800, 1800));
  const before = await outgoingCounts(page);
  await clickSend(page, SEND_BTN, COMPOSE);

  const start = Date.now();
  let emptiedAt = 0, pressedEnter = false;
  while (Date.now() < start + 30000) {
    if (await grew(page, before)) {
      await page.waitForTimeout(1500);
      return true;
    }
    if (!(await composeText(page))) {
      emptiedAt ||= Date.now();
      if (Date.now() - emptiedAt > 6000) return false;
    } else if (!pressedEnter && Date.now() - start > 5000) {
      await pressEnter(page, COMPOSE);
      pressedEnter = true;
    }
    await page.waitForTimeout(500);
  }
  if (!(await composeText(page))) return false;
  throw new Error('message is still in the chat box – it was not sent');
}

class ImageNotSent extends Error {}

/** Attach the poster and send it with `caption`. true = confirmed in the chat, false = sent but not confirmed. */
export async function sendImage(page, image, caption) {
  let before;
  try {
    await page.locator(ATTACH_BTN).first().click({ timeout: 10000 });
    await page.waitForTimeout(800);
    const menuItem = page.getByText(/photos\s*(&|and)\s*videos/i).first();
    if (await menuItem.count()) {
      const [chooser] = await Promise.all([
        page.waitForEvent('filechooser', { timeout: 10000 }),
        menuItem.click(),
      ]);
      await chooser.setFiles(image);
    } else {
      let input = null;
      for (const sel of IMAGE_INPUTS) {
        if (await page.locator(sel).count()) { input = page.locator(sel).first(); break; }
      }
      if (!input) throw new Error("no 'Photos & videos' option in the attach menu");
      await input.setInputFiles(image);
    }
    const box = page.locator(CAPTION).last();
    await box.waitFor({ state: 'visible', timeout: 20000 });
    if (caption) {
      await box.click({ timeout: 5000 }).catch(() => box.focus());
      const lines = caption.split('\n');
      for (let i = 0; i < lines.length; i++) {
        if (i) await page.keyboard.press('Shift+Enter');
        if (lines[i]) await page.keyboard.insertText(lines[i]);
      }
    }
    await page.waitForTimeout(rand(800, 1500));
    before = await outgoingCounts(page);
  } catch (e) {
    console.log(`   🐞 poster details saved: ${await saveDebug(page, 'poster')}`);
    for (let i = 0; i < 2; i++) { await page.keyboard.press('Escape'); await page.waitForTimeout(400); }
    throw new ImageNotSent(String(e.message || e).split('\n')[0].slice(0, 150));
  }
  await clickSend(page, MEDIA_SEND_BTN, CAPTION);
  const start = Date.now();
  let closedAt = 0, pressedEnter = false;
  while (Date.now() < start + 60000) {
    const editorOpen = await page.locator(CAPTION).count();
    if (!editorOpen && (await grew(page, before))) {
      await page.waitForTimeout(2500);
      return true;
    }
    if (!editorOpen) {
      // The photo screen closed, so WhatsApp took the poster; give the chat a moment to show it.
      closedAt ||= Date.now();
      if (Date.now() - closedAt > 8000) return false;
    } else if (!pressedEnter && Date.now() - start > 5000) {
      await pressEnter(page, CAPTION);
      pressedEnter = true;
    }
    await page.waitForTimeout(500);
  }
  if (!(await page.locator(CAPTION).count())) return false;
  await page.keyboard.press('Escape');
  throw new Error('poster is still on the send screen – it was not sent');
}

/** Send the pitch to one number. Returns [status: 'sent' | 'invalid', notes]. */
async function sendPitch(page, phone, text, image) {
  const notes = [];
  const textOnly = async () => {
    if ((await openChat(page, phone, text)) === 'invalid') throw new Error('chat did not open for the text');
    if (!(await sendPrefilled(page))) notes.push('text not confirmed');
  };
  if (!image) {
    if ((await openChat(page, phone, text)) === 'invalid') return ['invalid', notes];
    if (!(await sendPrefilled(page))) notes.push('not confirmed');
    return ['sent', notes];
  }
  if ((await openChat(page, phone)) === 'invalid') return ['invalid', notes];
  const caption = text.length <= CAPTION_LIMIT ? text : '';
  try {
    if (!(await sendImage(page, image, caption))) notes.push('poster not confirmed');
  } catch (e) {
    if (!(e instanceof ImageNotSent)) throw e;
    console.log(`   ⚠️  poster not attached (${e.message}); sending the text only`);
    notes.push('poster not sent');
    await textOnly();
    return ['sent', notes];
  }
  if (!caption) await textOnly();
  return ['sent', notes];
}

/** Screenshot + selector counts so a changed WhatsApp layout can be fixed. Saved under data/debug (git-ignored). */
export async function saveDebug(page, phone) {
  const folder = path.join(DATA_DIR, 'debug');
  fs.mkdirSync(folder, { recursive: true });
  const stamp = now().replace(/[-:]/g, '').replace(' ', '-');
  const stem = path.join(folder, `${stamp}-${phone.slice(-4)}`);
  await page.screenshot({ path: `${stem}.png` }).catch(() => {});
  const checks = { COMPOSE, SEND_BTN, ATTACH_BTN, CAPTION, ...Object.fromEntries(OUTGOING.map((sel, i) => [`OUTGOING[${i}]`, sel])) };
  const lines = [`url: ${page.url().split('?')[0]}`];
  for (const [name, sel] of Object.entries(checks)) {
    lines.push(`${name}: ${await page.locator(sel).count().catch((e) => `error ${e.message}`)}   (${sel})`);
  }
  try {
    lines.push(`chat box text length: ${(await composeText(page)).length}`);
    const icons = await page.$$eval('[data-icon]', (els) => [...new Set(els.map((e) => e.dataset.icon))].slice(0, 80));
    lines.push(`data-icon values: ${icons.join(', ')}`);
  } catch { /* page may be gone */ }
  fs.writeFileSync(`${stem}.txt`, lines.join('\n') + '\n', 'utf8');
  return `${stem}.png/.txt`;
}

const sentToday = (rows) => rows.filter((r) => r.sent_at.startsWith(today())).length;

function eligible(rows, args, optOut) {
  const statuses = new Set([...NEW_STATUSES, ...(args['retry-failed'] ? ['failed'] : [])]);
  return rows.filter((r) => {
    if (!statuses.has(r.status) || r.is_mobile !== 'yes' || !r.phone || optOut.has(r.phone)) return false;
    if (args.pincode && r.pincode !== args.pincode) return false;
    if (args['pincode-match-only'] && r.pincode_match !== 'yes') return false;
    if (args['only-hot'] && r.hot_lead !== 'yes') return false;
    if (!leadMatches(r, args.categoryWords)) return false;
    return true;
  });
}

async function checkReplies(page, rows, leadsPath) {
  const targets = rows.filter((r) => r.status === 'sent');
  console.log(`Checking ${targets.length} chats for replies…`);
  for (const r of targets) {
    let incoming;
    try {
      if ((await openChat(page, r.phone)) !== 'ok') continue;
      await page.waitForTimeout(2500);
      incoming = await page.locator('div.message-in').allInnerTexts();
    } catch (e) {
      console.log(`   ⚠️  ${r.name.slice(0, 30)}: ${e.message}`);
      continue;
    }
    if (!incoming.length) continue;
    const last = incoming.slice(-3).join(' ').replace(/\n/g, ' ');
    if (STOP_RE.test(last)) {
      r.status = 'stop';
      addOptOut(r.phone);
    } else {
      r.status = 'replied';
    }
    r.notes = [last.slice(0, 200), r.notes].filter(Boolean).join(' | ');
    console.log(`   💬 ${r.status.padEnd(8)} ${r.name.slice(0, 30).padEnd(30)} ${last.slice(0, 60)}`);
    saveLeads(rows, leadsPath);
    await sleep(rand(3000, 6000));
  }
}

const HELP = `Usage: node send_whatsapp.mjs [options]
  --pincode 637101         only leads found for this PIN code
  --pincode-match-only     only shops whose address has the PIN code
  --only-hot               only shops with no website or few reviews
  --categories food,textile  only these shop groups / words (default: food; 'all' = no filter)
  --list-categories        show the category groups
  --retry-failed           also retry leads whose last send failed
  --limit 20               max messages this run
  --daily-cap 30           max messages per day across runs
  --min-delay 60 --max-delay 150   seconds between messages
  --batch-size 10 --batch-break 600   long break after this many messages
  --any-time               allow sending outside 10:00–19:00
  --sender-name "Naveen"   used in the message
  --variant 4              always use this message block (1 = first in message_templates.txt); default random
  --image poster.png       poster to send with the message (default: rightoffers_poster.png if it exists)
  --no-image               send the text only, even if the poster exists
  --templates file --leads file
  --dry-run                print the messages, send nothing
  --test-number 9198...    send one sample to this number only (no CSV change)
  --check-replies          read sent chats and mark replied / stop
  --login-timeout 180`;

async function main() {
  const { values: args } = parseArgs({
    options: {
      pincode: { type: 'string' },
      'pincode-match-only': { type: 'boolean', default: false },
      'only-hot': { type: 'boolean', default: false },
      categories: { type: 'string' },
      category: { type: 'string' },
      'list-categories': { type: 'boolean', default: false },
      'retry-failed': { type: 'boolean', default: false },
      limit: { type: 'string', default: '20' },
      'daily-cap': { type: 'string', default: '30' },
      'min-delay': { type: 'string', default: '60' },
      'max-delay': { type: 'string', default: '150' },
      'batch-size': { type: 'string', default: '10' },
      'batch-break': { type: 'string', default: '600' },
      'any-time': { type: 'boolean', default: false },
      'sender-name': { type: 'string', default: 'RightOffers team' },
      variant: { type: 'string', default: '0' },
      image: { type: 'string' },
      'no-image': { type: 'boolean', default: false },
      templates: { type: 'string', default: path.join(HERE, 'message_templates.txt') },
      leads: { type: 'string', default: LEADS_CSV },
      'dry-run': { type: 'boolean', default: false },
      'test-number': { type: 'string' },
      'check-replies': { type: 'boolean', default: false },
      'login-timeout': { type: 'string', default: '180' },
      help: { type: 'boolean', short: 'h', default: false },
    },
  });
  if (args.help) { console.log(HELP); return; }
  if (args['list-categories']) { console.log(categoriesHelp()); return; }
  const categoryText = args.categories ?? args.category ?? DEFAULT_CATEGORIES;
  args.categoryWords = expandCategories(categoryText);
  const num = (k) => Number(args[k]);
  const sender = args['sender-name'];
  const leadsPath = args.leads;
  const rows = loadLeads(leadsPath);
  const templates = loadTemplates(args.templates);
  if (!templates.length) throw new Error('No message templates found.');
  const optOut = loadOptOut();
  const variant = num('variant');
  if (!Number.isInteger(variant) || variant < 0 || variant > templates.length) {
    throw new Error(`--variant must be 1–${templates.length} (message_templates.txt has ${templates.length} messages).`);
  }
  let image = null;
  if (args.image && !args['no-image']) {
    image = path.resolve(args.image);
    if (!fs.existsSync(image)) throw new Error(`Image not found: ${image}`);
  } else if (!args['no-image']) {
    image = findDefaultImage();
  }
  if (image) {
    console.log(`🖼️  Poster: ${image}`);
  } else if (args['no-image']) {
    console.log('Poster: off (--no-image), text only');
  } else {
    const pics = fs.readdirSync(HERE).filter((f) => IMAGE_EXTS.has(path.extname(f).toLowerCase())).sort();
    console.log('⚠️  NO POSTER FOUND – sending text only.');
    console.log(`   Put the poster here: ${DEFAULT_IMAGE}`);
    console.log(`   Image files in that folder now: ${pics.length ? pics.join(', ') : 'none'}`);
  }

  let queue = [];
  if (args['test-number']) {
    const sample = eligible(rows, args, optOut)[0] || { ...emptyLead(), name: 'Sri Murugan Bakery', area: 'Namma ooru' };
    queue = [{ ...sample, phone: normalizePhone(args['test-number'])[0] }];
  } else if (!args['check-replies']) {
    const hour = new Date().getHours();
    if (!args['dry-run'] && !args['any-time'] && !(hour >= 10 && hour < 19)) {
      console.log('Outside 10:00–19:00. Shop owners are busy or resting; use --any-time to override.');
      process.exit(1);
    }
    const leftToday = num('daily-cap') - sentToday(rows);
    if (leftToday <= 0 && !args['dry-run']) {
      console.log(`Daily cap of ${args['daily-cap']} reached. Try again tomorrow.`);
      process.exit(1);
    }
    const max = args['dry-run'] ? num('limit') : Math.min(num('limit'), leftToday);
    queue = eligible(rows, args, optOut).slice(0, Math.max(0, max));
    console.log(`Categories: ${categoryText}`);
    console.log(`${queue.length} shops to message (sent today: ${sentToday(rows)}/${args['daily-cap']}).`);
  }

  if (args['dry-run']) {
    for (const lead of queue) {
      const [v, text] = render(templates, lead, sender, variant);
      const how = !image ? 'text only' : text.length <= CAPTION_LIMIT ? 'poster + caption' : 'poster, then text';
      console.log(`\n──── ${lead.name}  +${lead.phone}  (variant ${v}, ${how}, ${text.length} chars) ────\n${text}`);
    }
    return;
  }
  if (!queue.length && !args['check-replies']) {
    console.log('Nothing to send. Run find_leads first or relax the filters (e.g. --categories all).');
    return;
  }

  const isTest = Boolean(args['test-number']);
  const ctx = await launchPersistent(WA_PROFILE_DIR);
  const page = ctx.pages()[0] || (await ctx.newPage());
  let stopping = false;
  process.on('SIGINT', () => {
    if (stopping) process.exit(130);
    stopping = true;
    console.log('\nStopping after the current message… (Ctrl+C again to quit now)');
  });

  try {
    await waitForLogin(page, num('login-timeout'));
    if (args['check-replies']) {
      await checkReplies(page, rows, leadsPath);
      return;
    }

    let sent = 0;
    for (let i = 0; i < queue.length && !stopping; i++) {
      const lead = queue[i];
      const [usedVariant, text] = render(templates, lead, sender, variant);
      const label = `[${i + 1}/${queue.length}] ${lead.name.slice(0, 35).padEnd(35)} +${lead.phone}`;
      try {
        const [result, notes] = await sendPitch(page, lead.phone, text, image);
        if (result === 'invalid') {
          console.log(`${label}  ✖ not on WhatsApp`);
          lead.status = 'invalid';
        } else {
          const extra = notes.length ? `  (${notes.join(', ')} – check this chat on your phone)` : '';
          console.log(`${label}  ✔ sent (variant ${usedVariant})${extra}`);
          Object.assign(lead, { status: 'sent', variant: String(usedVariant), sent_at: now() });
          if (notes.length) lead.notes = [notes.join(', '), lead.notes].filter(Boolean).join(' | ');
          sent++;
        }
      } catch (e) {
        console.log(`${label}  ⚠️  failed: ${e.message}`);
        console.log(`   🐞 details saved: ${await saveDebug(page, lead.phone)}`);
        lead.status = 'failed';
        lead.notes = [`${now()} ${e.message}`.slice(0, 200), lead.notes].filter(Boolean).join(' | ');
      }

      if (isTest) break;
      saveLeads(rows, leadsPath);
      if (i === queue.length - 1 || stopping) break;
      const batch = num('batch-size'), brk = num('batch-break');
      const pause = sent && sent % batch === 0
        ? rand(brk * 0.8, brk * 1.2)
        : rand(num('min-delay'), num('max-delay'));
      if (sent && sent % batch === 0) console.log(`☕ Long break ${Math.round(pause)} s after ${sent} messages…`);
      // Sleep in 1 s steps so Ctrl+C stops quickly.
      for (let t = 0; t < pause && !stopping; t++) await sleep(1000);
    }
    if (!isTest) console.log(`\n✅ Sent ${sent}. Results saved in ${leadsPath}`);
  } finally {
    if (!isTest) saveLeads(rows, leadsPath);
    await ctx.close();
  }
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  main().catch((e) => { console.error(e.message || e); process.exit(1); });
}
