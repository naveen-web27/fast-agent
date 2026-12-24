# RightOffers auto leads & WhatsApp pitch – Windows steps (Python)

Every command below is for **PowerShell** (Start → type `PowerShell` → open it). Copy one block at a time.

---

## Step 0 – Install once

1. **Python 3.12**: https://www.python.org/downloads/windows/ → run the installer → tick **"Add python.exe to PATH"** → Install.
2. **Git**: https://git-scm.com/download/win → run the installer with the default options.
3. **Google Chrome**: https://www.google.com/chrome/ (skip if already installed).
4. Close PowerShell and open it again, then check:

```powershell
py --version
git --version
```

`py` should print `Python 3.12.x` (3.10 or newer is fine). If `py` is not found, use `python` instead of `py` below.

## Step 1 – Get the code (git clone)

```powershell
mkdir C:\rightoffers -Force
cd C:\rightoffers
git clone https://github.com/naveen-web27/fast-agent.git
cd C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch
dir
```

You should see `find_leads.py`, `send_whatsapp.py`, `common.py`, `message_templates.txt` and `requirements.txt`.
If the repo is private, a GitHub sign-in window opens the first time. Sign in with your GitHub account.

Get the latest changes later:

```powershell
cd C:\rightoffers\fast-agent
git pull
```

> The `data` folder (leads CSV, opt-out list, WhatsApp login) is never in git. It is created on this laptop at the first
> run and stays there; `git pull` doesn't touch it.

## Step 2 – Set up Python packages (once)

```powershell
cd C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Only if Google Chrome is **not** installed:

```powershell
.venv\Scripts\python -m playwright install chromium
```

> Every command below starts with `.venv\Scripts\python`. You don't need to "activate" anything, so PowerShell's
> script-permission errors can't happen.

## Step 3 – Small test: find 5 bakeries

```powershell
cd C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch
.venv\Scripts\python find_leads.py 637101 --categories bakery --max-per-category 5
```

A Chrome window opens Google Maps and goes through the shops. At the end you should see `✅ Done. … new leads`.
If Google shows a "Before you continue" or CAPTCHA page, click Accept or solve it in that window.

Open the results (close Excel again before you send messages):

```powershell
start data\leads.csv
```

## Step 4 – Add the poster and preview the message (sends nothing)

Put your poster in the same folder as `send_whatsapp.py`, with the exact name **`rightoffers_poster.png`**:

```
C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch\rightoffers_poster.png
```

**Option A – File Explorer:** paste `C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch` in the address
bar, drag the poster into that window and rename it. Windows hides `.png`, so type only `rightoffers_poster`, or it
becomes `rightoffers_poster.png.png`.

**Option B – PowerShell** (poster is in Downloads; `.` means "this folder"):

```powershell
cd C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch
copy $HOME\Downloads\rightoffers_poster.png .
dir
```

`dir` must list `rightoffers_poster.png`.

When this file exists, every shop gets the poster with the message as its caption (one WhatsApp message). Without the
file, only the text is sent. Use `--no-image` to skip the poster for a run.

`--variant 4` = always send the 4th message in `message_templates.txt` (the Tamil one). Without `--variant`, each shop
gets a random one of the 4.

```powershell
.venv\Scripts\python send_whatsapp.py --dry-run --variant 4 --sender-name "Naveen"
```

The top must say `🖼️  Poster: C:\rightoffers\…\rightoffers_poster.png`, and each message `(variant 4, poster + caption, …)`.
If it says `⚠️ NO POSTER FOUND`, it prints the exact folder to put it in and the images it sees there.

To change the text, edit the message file and preview again:

```powershell
notepad message_templates.txt
```

## Step 5 – Send one test message to your own phone

Use a number that is **not** the WhatsApp you will log in with (e.g. a family member's or your second number).
Write it as 91 + 10 digits.

```powershell
.venv\Scripts\python send_whatsapp.py --test-number 91XXXXXXXXXX --variant 4 --sender-name "Naveen"
```

The first time, Chrome shows a **QR code**. On your phone: WhatsApp → ⋮ → **Linked devices** → **Link a device** →
scan it. The login is saved in `data\wa-profile`, so you only scan once.

Check on that phone that **the poster arrived with the Tamil text under it**. If you see `poster not attached …
sending the text only`, WhatsApp's attach button has changed. Send me the output; meanwhile `--no-image` sends text only.

## Step 6 – Find shops for the PIN code (choose categories)

By default it finds **food shops**: restaurant, biryani hotel, bakery, sweet shop, tea shop, juice shop, ice cream,
fast food, mess, caterers.

```powershell
.venv\Scripts\python find_leads.py 637101
```

Pick other shop types with `--categories`: a group name, your own words, or both, comma-separated:

```powershell
# see all groups
.venv\Scripts\python find_leads.py --list-categories

# one group
.venv\Scripts\python find_leads.py 637101 --categories textile

# several groups + your own word
.venv\Scripts\python find_leads.py 637101 --categories "food,textile,mobile shop"

# every group
.venv\Scripts\python find_leads.py 637101 --categories all
```

| Group | Searches |
|---|---|
| `food` (default) | restaurant, biryani hotel, bakery, sweet shop, tea shop, juice shop, ice cream shop, fast food, mess, caterers |
| `textile` | textile shop, saree shop, readymade showroom, kids wear shop, mens wear shop |
| `mobile` | mobile shop, electronics shop, computer shop |
| `grocery` | supermarket, grocery store, departmental store, fruit shop |
| `beauty` | beauty parlour, salon, bridal makeup |
| `jewellery` | jewellery shop, fancy store, gift shop |
| `home` | furniture shop, hardware shop, electrical shop, paint shop |
| `others` | footwear shop, optical shop, stationery shop, bike showroom |

Each search takes about 1–2 min. Run it again for another PIN code, e.g. `.venv\Scripts\python find_leads.py 637102`.
Shops already in the CSV are skipped.

## Step 7 – Send the pitch

```powershell
.venv\Scripts\python send_whatsapp.py --pincode 637101 --limit 10 --variant 4 --sender-name "Naveen"
```

- This sends only to **food shops** by default. For others add `--categories textile` (or `"food,textile"`, or `all`).
- First week: keep `--limit 10`. Later go up to 20 (max 30 per day).
- It only sends between 10:00 and 19:00 and waits 1–2.5 min between messages, so leave the window open.
- Stop at any time with **Ctrl + C**. Progress is saved, and nobody gets the message twice.

Useful variations:

```powershell
# only "hot" shops (no website / few reviews)
.venv\Scripts\python send_whatsapp.py --pincode 637101 --only-hot --limit 10 --variant 4 --sender-name "Naveen"

# only textile shops / only bakeries / every shop type
.venv\Scripts\python send_whatsapp.py --pincode 637101 --categories textile --limit 10 --variant 4 --sender-name "Naveen"
.venv\Scripts\python send_whatsapp.py --pincode 637101 --categories bakery --limit 10 --variant 4 --sender-name "Naveen"
.venv\Scripts\python send_whatsapp.py --pincode 637101 --categories all --limit 10 --variant 4 --sender-name "Naveen"

# retry shops where sending failed earlier (first check those chats on your phone – see "Problems")
.venv\Scripts\python send_whatsapp.py --pincode 637101 --retry-failed --limit 10 --variant 4 --sender-name "Naveen"

# all options
.venv\Scripts\python send_whatsapp.py --help
```

## Step 8 – Next day: check replies

```powershell
.venv\Scripts\python send_whatsapp.py --check-replies
start data\leads.csv
```

`status` becomes `replied` (the reply is in `notes`) or `stop` (added to `data\opt_out.txt`, never messaged again).
Reply to interested shops yourself and help them add their shop on rightoffers.in.

---

## Daily routine (after setup)

```powershell
cd C:\rightoffers\fast-agent\marketing\rightoffers\auto_leads_pitch
.venv\Scripts\python send_whatsapp.py --check-replies
.venv\Scripts\python send_whatsapp.py --pincode 637101 --limit 10 --variant 4 --sender-name "Naveen"
```

## Problems

| You see | Do this |
|---|---|
| `py` / `python` is not recognized | Reinstall Python with **"Add python.exe to PATH"** ticked, then open a new PowerShell |
| `git` is not recognized | Install Git (Step 0), then open a new PowerShell |
| `find_leads.py` missing after clone | The tool isn't pushed to GitHub yet. Push it from the Mac, then run `git pull` |
| `No module named 'playwright'` | Run Step 2 again, and use `.venv\Scripts\python`, not plain `python` |
| `Executable doesn't exist` / Chrome not found | `.venv\Scripts\python -m playwright install chromium` |
| `leads.csv is open in another program` | Close the CSV in Excel; the script saves automatically once it is closed |
| `⚠️ NO POSTER FOUND – sending text only` | Copy the poster to the path it prints (`Put the poster here: …`). It also lists the images it sees in that folder. Names like `rightoffers_poster.png.png` or `.jpg` are accepted |
| Only text arrives, no poster, and no `🖼️ Poster:` line at the top | Old code on the laptop: run `git pull` (Step 1) |
| `poster not attached` + `🐞 poster details saved: data\debug\…` | WhatsApp changed its attach menu. Send me the `.txt` file from `data\debug`; use `--no-image` meanwhile |
| `0 shops to message` | Leads are found but filtered out. Default is food shops; add `--categories all` (or the group you searched) |
| `poster not attached … sending the text only` | WhatsApp changed its attach button. Send me the output; use `--no-image` until it is fixed |
| `Outside 10:00–19:00` | Send in the daytime, or add `--any-time` |
| `Daily cap of 30 reached` | Wait until tomorrow |
| QR code timed out | Run the command again and scan within 3 minutes |
| Many `not on WhatsApp` / nobody replies | Pause a few days, then send fewer per day |
| Message typed but not sent / chat never opens | WhatsApp changed its page. Send me the output so I can update `LOGGED_IN`, `COMPOSE`, `SEND_BTN` in `send_whatsapp.py` |
| `failed: could not confirm the message was sent` (older version) | The message often **did** go out. Run `git pull` to get the fix. Check those chats on your phone: if the message is there, open `data\leads.csv` and change that shop's `status` from `failed` to `sent`, so `--retry-failed` doesn't send it twice |
| `✔ sent (not confirmed – check this chat on your phone)` | The chat box emptied (WhatsApp took the message), but the script couldn't see it in the chat. Look at a few on your phone. If they arrived, it's fine; the shop is saved as `sent` |
| `failed: …` + `🐞 details saved: data\debug\….png/.txt` | Open the `.png` to see what WhatsApp showed. Send me the `.txt` file (not the screenshot, it shows the chat) so I can update the selectors |
| `0 places listed` for every category | Google changed Maps or is blocking you. Try later; if it keeps happening, send me the output |

## Before a big run

- Use a separate **WhatsApp Business** number, not your personal one. Unknown bulk messages can get a number banned.
- Always respect STOP. To block a number by hand, add it as a line in `data\opt_out.txt`.
- Don't share the `data` folder. It has the shops' phone numbers and your WhatsApp login.
