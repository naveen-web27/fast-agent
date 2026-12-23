#!/usr/bin/env node
// Send the RightOffers pitch to shops in data/leads.csv through WhatsApp Web.
// Numbers do not need to be saved as contacts. First run: scan the QR code (WhatsApp → Linked devices).
//
//   node send_whatsapp.mjs --dry-run                    preview messages, sends nothing
//   node send_whatsapp.mjs --test-number 9198xxxxxxxx   send one sample to yourself
//   node send_whatsapp.mjs --pincode 637101 --limit 20  send for real
//   node send_whatsapp.mjs --check-replies              mark replied / STOP leads
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import {
  HERE, LEADS_CSV, NEW_STATUSES, WA_PROFILE_DIR, addOptOut, emptyLead, launchPersistent, loadLeads,
  loadOptOut, normalizePhone, now, rand, saveLeads, sleep, today,
} from './lib.mjs';

const LOGGED_IN = '#pane-side, div[aria-label="Chat list"], [data-icon="new-chat-outline"]';
const COMPOSE = 'footer div[contenteditable="true"][role="textbox"], footer div[contenteditable="true"]';
const SEND_BTN = 'button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]';
const INVALID_TEXT = 'text=/phone number shared via url is invalid/i';
const STOP_RE = /\b(stop|unsubscribe|venda|vendaam|venam|vendam|no thanks)\b|வேண்டாம்|நிறுத்து/i;

export function loadTemplates(file) {
  const text = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter((l) => !l.trimStart().startsWith('#')).join('\n');
  return text.split('\n---\n').map((b) => b.trim()).filter(Boolean);
}

/** Drop SEO tails such as 'Sri Bakery - Best Cakes in Salem | Order now'. */
export const cleanName = (name) => (name.split(/\s+[|\-–]\s+/)[0] || name).trim();

export function render(templates, lead, sender) {
  const idx = Math.floor(Math.random() * templates.length);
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

async function sendPrefilled(page) {
  const box = page.locator(COMPOSE).last();
  let deadline = Date.now() + 15000;
  while (!(await box.innerText()).trim()) {
    if (Date.now() > deadline) throw new Error('message text did not load into the chat box');
    await page.waitForTimeout(500);
  }
  await page.waitForTimeout(rand(800, 1800));
  const before = await page.locator('div.message-out').count();
  const btn = page.locator(SEND_BTN).last();
  if (await btn.count()) await btn.click();
  else await box.press('Enter');
  deadline = Date.now() + 30000;
  while (Date.now() < deadline) {
    if ((await page.locator('div.message-out').count()) > before && !(await box.innerText()).trim()) {
      await page.waitForTimeout(1500);
      return;
    }
    await page.waitForTimeout(500);
  }
  throw new Error('could not confirm the message was sent');
}

const sentToday = (rows) => rows.filter((r) => r.sent_at.startsWith(today())).length;

function eligible(rows, args, optOut) {
  const statuses = new Set([...NEW_STATUSES, ...(args['retry-failed'] ? ['failed'] : [])]);
  return rows.filter((r) => {
    if (!statuses.has(r.status) || r.is_mobile !== 'yes' || !r.phone || optOut.has(r.phone)) return false;
    if (args.pincode && r.pincode !== args.pincode) return false;
    if (args['pincode-match-only'] && r.pincode_match !== 'yes') return false;
    if (args['only-hot'] && r.hot_lead !== 'yes') return false;
    if (args.category && !`${r.category} ${r.search_category}`.toLowerCase().includes(args.category.toLowerCase())) return false;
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
  --category bakery        only leads whose category contains this word
  --retry-failed           also retry leads whose last send failed
  --limit 20               max messages this run
  --daily-cap 30           max messages per day across runs
  --min-delay 60 --max-delay 150   seconds between messages
  --batch-size 10 --batch-break 600   long break after this many messages
  --any-time               allow sending outside 10:00–19:00
  --sender-name "Naveen"   used in the message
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
      category: { type: 'string' },
      'retry-failed': { type: 'boolean', default: false },
      limit: { type: 'string', default: '20' },
      'daily-cap': { type: 'string', default: '30' },
      'min-delay': { type: 'string', default: '60' },
      'max-delay': { type: 'string', default: '150' },
      'batch-size': { type: 'string', default: '10' },
      'batch-break': { type: 'string', default: '600' },
      'any-time': { type: 'boolean', default: false },
      'sender-name': { type: 'string', default: 'RightOffers team' },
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
  const num = (k) => Number(args[k]);
  const sender = args['sender-name'];
  const leadsPath = args.leads;
  const rows = loadLeads(leadsPath);
  const templates = loadTemplates(args.templates);
  if (!templates.length) throw new Error('No message templates found.');
  const optOut = loadOptOut();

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
    console.log(`${queue.length} shops to message (sent today: ${sentToday(rows)}/${args['daily-cap']}).`);
  }

  if (args['dry-run']) {
    for (const lead of queue) {
      const [v, text] = render(templates, lead, sender);
      console.log(`\n──── ${lead.name}  +${lead.phone}  (variant ${v}) ────\n${text}`);
    }
    return;
  }
  if (!queue.length && !args['check-replies']) {
    console.log('Nothing to send. Run find_leads first or relax the filters.');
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
      const [variant, text] = render(templates, lead, sender);
      const label = `[${i + 1}/${queue.length}] ${lead.name.slice(0, 35).padEnd(35)} +${lead.phone}`;
      try {
        if ((await openChat(page, lead.phone, text)) === 'invalid') {
          console.log(`${label}  ✖ not on WhatsApp`);
          lead.status = 'invalid';
        } else {
          await sendPrefilled(page);
          console.log(`${label}  ✔ sent (variant ${variant})`);
          Object.assign(lead, { status: 'sent', variant: String(variant), sent_at: now() });
          sent++;
        }
      } catch (e) {
        console.log(`${label}  ⚠️  failed: ${e.message}`);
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
