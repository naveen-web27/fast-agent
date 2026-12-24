# RightOffers – auto leads & WhatsApp pitch

Find local shops for a PIN code on Google Maps, save them to a CSV, then send each owner a RightOffers pitch on
WhatsApp Web. You don't need to save the numbers as contacts. Everything runs on your Mac with Playwright and your Google Chrome.

```
PIN code ──► find_leads ──► data/leads.csv ──► send_whatsapp ──► WhatsApp Web
              (Google Maps)   (status column)     (sent / invalid / replied / stop)
```

There are two versions with the same options, CSV, templates and `data/` folder, so you can use either one or both:

| | Node.js (`*.mjs`) | Python (`*.py`) |
|---|---|---|
| Setup | `npm install` | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` |
| Run | `node find_leads.mjs …` / `node send_whatsapp.mjs …` | `.venv/bin/python find_leads.py …` / `.venv/bin/python send_whatsapp.py …` |

The examples below use Node. For Python, swap the command; the options are the same.

## One-time setup

**Windows laptop (Python):** follow [WINDOWS-STEPS.md](WINDOWS-STEPS.md). It has every command, step by step.

```bash
cd marketing/rightoffers/auto_leads_pitch
npm install        # Node 18.3+. Uses your installed Google Chrome; no browser download needed
```

If Google Chrome isn't installed, also run `npx playwright install chromium` (or `.venv/bin/playwright install chromium`).
Windows + Python: use `.venv\Scripts\python` instead of `.venv/bin/python`.

**Office laptops:** a company proxy such as Zscaler can block `pip install` (`403 Forbidden`; `npm install` through the
company registry still works). It also shows a warning page before WhatsApp Web and inspects the traffic. The sender
tells you when it sees that page. Clicking Continue is your call, so check your company's IT policy first, or use a personal
laptop and network.

## 1. Find leads

```bash
node find_leads.mjs 637101
node find_leads.mjs 637101 --categories "food,textile,saree shop" --max-per-category 30
node find_leads.mjs --list-categories
```

A Chrome window opens and searches Google Maps for each shop type near the PIN code. `--categories` takes group names
(`food` is the default, plus `textile`, `mobile`, `grocery`, `beauty`, `jewellery`, `home`, `others` and `all`), your own
search words, or both. The groups are in `CATEGORY_GROUPS` in `common.py` / `lib.mjs`. It opens every place and saves:

| Column | Meaning |
|---|---|
| `phone` | `91XXXXXXXXXX` for mobiles (WhatsApp format); landlines start with `0` |
| `is_mobile` | `yes` = can be messaged. Landlines are kept but never messaged |
| `pincode_match` | `yes` if the shop's address contains the PIN code (Maps also returns nearby towns) |
| `hot_lead` | `yes` = no website or fewer than 20 reviews: most likely to want more customers |
| `area` | Town or village from the address, used in the message |
| `status` | `new` → `sent` / `invalid` (not on WhatsApp) / `failed`; later `replied` / `stop`. Edit it by hand too (e.g. `interested`, `onboarded`) |

Running it again (or for another PIN code) only adds new shops. Existing statuses are kept.

## 2. Check the message

Edit [message_templates.txt](message_templates.txt). It has 4 variants (2 Tanglish, 1 English, 1 Tamil). Each shop gets
one at random, and the `variant` column shows which one, so you can see which variant gets more replies. Use
`--variant 4` to always send one block (here the Tamil one).

**Poster:** save the image as `rightoffers_poster.png` in this folder. Every message is then sent as that photo with the
text as its caption (if the text is over 1,000 characters, the photo goes first and the text after it). Use `--image other.png` for a different
file, or `--no-image` for text only. If attaching fails, the text is still sent and `notes` says `poster not sent`.

```bash
node send_whatsapp.mjs --dry-run --pincode 637101 --limit 5 --sender-name "Naveen"
node send_whatsapp.mjs --test-number 91XXXXXXXXXX --sender-name "Naveen"   # send one to yourself
```

The first browser run shows a QR code. On your phone, open WhatsApp → **Linked devices** → **Link a device** and scan it.
The login is saved in `data/wa-profile/`, so you only scan once.

## 3. Send

```bash
node send_whatsapp.mjs --pincode 637101 --sender-name "Naveen"
node send_whatsapp.mjs --pincode 637101 --only-hot --categories bakery --limit 10
node send_whatsapp.mjs --pincode 637101 --categories "textile,beauty"   # default: food; 'all' = every lead
```

For each shop it opens `web.whatsapp.com/send?phone=…&text=…`, waits for the chat and presses Send. The CSV is saved
after every message, so you can stop with **Ctrl+C** at any time and run it again later. Nobody gets the message twice.

Safety limits (defaults, all can be changed with flags, see `--help`):

- At most **20 per run** and **30 per day** (`--limit`, `--daily-cap`).
- A random **60–150 s** gap between messages, and a ~10 min break after every 10 (`--min-delay`, `--max-delay`, `--batch-size`, `--batch-break`).
- Sends only between **10:00 and 19:00** (`--any-time` to override).
- Never messages numbers in `data/opt_out.txt` (one number per line), or leads marked `stop`, `replied` or `invalid`.

## 4. Follow up on replies

```bash
node send_whatsapp.mjs --check-replies
```

This opens every `sent` chat. If the shop replied, the status becomes `replied` and the reply goes in `notes`. If the reply is
STOP / venaam / வேண்டாம், the status becomes `stop` and the number goes in `data/opt_out.txt`. Reply to interested owners
yourself and help them add their shop in RightOffers (Shop owners → add shop).

## Read this before a big run

- **WhatsApp can ban your number.** Sending to people who haven't saved your number breaks WhatsApp's terms, and
  every "Report / Block" from a shop owner counts against you. Use a WhatsApp Business number that isn't your personal
  one, start with 10–15 a day for the first week, and keep the message short and local. Stop for a few days if
  many numbers come back `invalid` or nobody replies.
- **Google Maps scraping** isn't allowed by Google's terms either. Keep it slow (the script already waits between pages),
  run it for one PIN code at a time and don't run it in a loop. If Google shows a CAPTCHA, solve it in the open window
  or try again later.
- Always honour STOP. Never message an opted-out number again.
- `data/` (phone numbers, WhatsApp login) is git-ignored. Don't share or commit it.
- If WhatsApp Web or Google Maps changes its page layout, update the selectors at the top of `send_whatsapp`
  (`LOGGED_IN`, `COMPOSE`, `SEND_BTN`) or in `extractPlace()` / `extract_place()` in `find_leads`, in both versions.
