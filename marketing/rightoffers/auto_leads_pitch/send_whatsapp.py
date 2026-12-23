"""Send the RightOffers pitch to shops in data/leads.csv through WhatsApp Web.

The numbers do not need to be saved as contacts. The first run opens WhatsApp Web: scan the QR code
with your phone (WhatsApp → Linked devices). The login is kept in data/wa-profile for later runs.

Usage:
    .venv/bin/python send_whatsapp.py --dry-run                   # preview messages, sends nothing
    .venv/bin/python send_whatsapp.py --test-number 9198xxxxxxxx  # send one sample to yourself
    .venv/bin/python send_whatsapp.py --pincode 637101 --limit 20 # send for real
    .venv/bin/python send_whatsapp.py --check-replies             # mark replied / STOP leads
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import Page, sync_playwright

from common import (
    FIELDS, HERE, LEADS_CSV, NEW_STATUSES, WA_PROFILE_DIR, add_opt_out, launch_persistent, load_leads,
    load_opt_out, normalize_phone, now, save_leads,
)

LOGGED_IN = '#pane-side, div[aria-label="Chat list"], [data-icon="new-chat-outline"]'
COMPOSE = 'footer div[contenteditable="true"][role="textbox"], footer div[contenteditable="true"]'
SEND_BTN = 'button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]'
INVALID_TEXT = "text=/phone number shared via url is invalid/i"
STOP_RE = re.compile(r"\b(stop|unsubscribe|venda|vendaam|venam|vendam|no thanks)\b|வேண்டாம்|நிறுத்து", re.I)


class SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def load_templates(path: Path) -> list[str]:
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#")]
    blocks = "\n".join(lines).split("\n---\n")
    return [b.strip() for b in blocks if b.strip()]


def clean_name(name: str) -> str:
    """Drop SEO tails such as 'Sri Bakery - Best Cakes in Salem | Order now'."""
    short = re.split(r"\s+[|\-–]\s+", name)[0].strip()
    return short or name.strip()


def render(templates: list[str], lead: dict, sender: str) -> tuple[int, str]:
    idx = random.randrange(len(templates))
    text = templates[idx].format_map(SafeDict(
        shop_name=clean_name(lead.get("name", "")) or "Sir/Madam",
        area=lead.get("area") or lead.get("pincode") or "unga ooru",
        category=lead.get("category", ""),
        sender_name=sender,
    ))
    return idx + 1, text


def wait_for_login(page: Page, timeout_s: int) -> None:
    page.goto("https://web.whatsapp.com/", wait_until="domcontentloaded")
    print("⏳ Waiting for WhatsApp Web. If a QR code shows, scan it: phone → WhatsApp → Linked devices.")
    page.wait_for_selector(LOGGED_IN, timeout=timeout_s * 1000)
    print("✅ WhatsApp Web is logged in.")


def open_chat(page: Page, phone: str, text: str = "") -> str:
    """Open a chat by number. Returns 'ok' or 'invalid' (number not on WhatsApp)."""
    url = f"https://web.whatsapp.com/send?phone={phone}"
    if text:
        url += f"&text={quote(text)}"
    page.goto(url, wait_until="domcontentloaded")
    deadline = time.time() + 90
    while time.time() < deadline:
        if page.locator(INVALID_TEXT).count():
            ok = page.locator('div[role="dialog"] button, [data-animate-modal-popup] button').first
            if ok.count():
                ok.click()
            return "invalid"
        if page.locator(COMPOSE).count():
            return "ok"
        page.wait_for_timeout(700)
    raise TimeoutError("chat did not open in 90 s")


def send_prefilled(page: Page) -> None:
    box = page.locator(COMPOSE).last
    deadline = time.time() + 15
    while not box.inner_text().strip():
        if time.time() > deadline:
            raise RuntimeError("message text did not load into the chat box")
        page.wait_for_timeout(500)
    page.wait_for_timeout(random.randint(800, 1800))
    before = page.locator("div.message-out").count()
    btn = page.locator(SEND_BTN).last
    if btn.count():
        btn.click()
    else:
        box.press("Enter")
    deadline = time.time() + 30
    while time.time() < deadline:
        if page.locator("div.message-out").count() > before and not box.inner_text().strip():
            page.wait_for_timeout(1500)
            return
        page.wait_for_timeout(500)
    raise RuntimeError("could not confirm the message was sent")


def sent_today(rows: list[dict]) -> int:
    today = datetime.now().strftime("%Y-%m-%d")
    return sum(1 for r in rows if r["sent_at"].startswith(today))


def eligible(rows: list[dict], args, opt_out: set[str]) -> list[dict]:
    out = []
    statuses = NEW_STATUSES | ({"failed"} if args.retry_failed else set())
    for r in rows:
        if r["status"] not in statuses or r["is_mobile"] != "yes" or not r["phone"]:
            continue
        if r["phone"] in opt_out:
            continue
        if args.pincode and r["pincode"] != args.pincode:
            continue
        if args.pincode_match_only and r["pincode_match"] != "yes":
            continue
        if args.only_hot and r["hot_lead"] != "yes":
            continue
        if args.category and args.category.lower() not in (r["category"] + " " + r["search_category"]).lower():
            continue
        out.append(r)
    return out


def check_replies(page: Page, rows: list[dict]) -> None:
    targets = [r for r in rows if r["status"] == "sent"]
    print(f"Checking {len(targets)} chats for replies…")
    for r in targets:
        try:
            if open_chat(page, r["phone"]) != "ok":
                continue
            page.wait_for_timeout(2500)
            incoming = page.locator("div.message-in").all_inner_texts()
        except Exception as e:
            print(f"   ⚠️  {r['name'][:30]}: {e}")
            continue
        if not incoming:
            continue
        last = " ".join(incoming[-3:]).replace("\n", " ")
        if STOP_RE.search(last):
            r["status"] = "stop"
            add_opt_out(r["phone"])
        else:
            r["status"] = "replied"
        r["notes"] = (last[:200] + " | " + r["notes"]).strip(" |")
        print(f"   💬 {r['status']:8} {r['name'][:30]:30} {last[:60]}")
        save_leads(rows)
        time.sleep(random.uniform(3, 6))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pincode", help="only leads found for this PIN code")
    ap.add_argument("--pincode-match-only", action="store_true", help="only shops whose address has the PIN code")
    ap.add_argument("--only-hot", action="store_true", help="only shops with no website or few reviews")
    ap.add_argument("--category", help="only leads whose category contains this word, e.g. bakery")
    ap.add_argument("--retry-failed", action="store_true", help="also retry leads whose last send failed")
    ap.add_argument("--limit", type=int, default=20, help="max messages this run")
    ap.add_argument("--daily-cap", type=int, default=30, help="max messages per day across runs")
    ap.add_argument("--min-delay", type=int, default=60, help="seconds between messages (min)")
    ap.add_argument("--max-delay", type=int, default=150, help="seconds between messages (max)")
    ap.add_argument("--batch-size", type=int, default=10, help="take a long break after this many messages")
    ap.add_argument("--batch-break", type=int, default=600, help="long break length in seconds")
    ap.add_argument("--any-time", action="store_true", help="allow sending outside 10:00–19:00")
    ap.add_argument("--sender-name", default="RightOffers team")
    ap.add_argument("--templates", default=str(HERE / "message_templates.txt"))
    ap.add_argument("--leads", default=str(LEADS_CSV))
    ap.add_argument("--dry-run", action="store_true", help="print the messages, send nothing")
    ap.add_argument("--test-number", help="send one sample message to this number only (no CSV change)")
    ap.add_argument("--check-replies", action="store_true", help="read sent chats and mark replied / stop")
    ap.add_argument("--login-timeout", type=int, default=180)
    args = ap.parse_args()

    leads_path = Path(args.leads)
    rows = load_leads(leads_path)
    templates = load_templates(Path(args.templates))
    if not templates:
        sys.exit("No message templates found.")
    opt_out = load_opt_out()

    if args.test_number:
        sample = next(iter(eligible(rows, args, opt_out)), None) or {
            **{k: "" for k in FIELDS}, "name": "Sri Murugan Bakery", "area": "Namma ooru"}
        queue = [{**sample, "phone": normalize_phone(args.test_number)[0]}]
    elif args.check_replies:
        queue = []
    else:
        hour = datetime.now().hour
        if not args.dry_run and not args.any_time and not (10 <= hour < 19):
            sys.exit("Outside 10:00–19:00. Shop owners are busy or resting; use --any-time to override.")
        left_today = args.daily_cap - sent_today(rows)
        if left_today <= 0 and not args.dry_run:
            sys.exit(f"Daily cap of {args.daily_cap} reached. Try again tomorrow.")
        queue = eligible(rows, args, opt_out)[: max(0, min(args.limit, left_today if not args.dry_run else args.limit))]
        print(f"{len(queue)} shops to message (sent today: {sent_today(rows)}/{args.daily_cap}).")

    if args.dry_run:
        for lead in queue:
            v, text = render(templates, lead, args.sender_name)
            print(f"\n──── {lead['name']}  +{lead['phone']}  (variant {v}) ────\n{text}")
        return
    if not queue and not args.check_replies:
        print("Nothing to send. Run find_leads.py first or relax the filters.")
        return

    with sync_playwright() as pw:
        ctx = launch_persistent(pw, WA_PROFILE_DIR)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            wait_for_login(page, args.login_timeout)
            if args.check_replies:
                check_replies(page, rows)
                return

            sent = 0
            for i, lead in enumerate(queue, 1):
                variant, text = render(templates, lead, args.sender_name)
                label = f"[{i}/{len(queue)}] {lead['name'][:35]:35} +{lead['phone']}"
                try:
                    if open_chat(page, lead["phone"], text) == "invalid":
                        print(f"{label}  ✖ not on WhatsApp")
                        lead["status"] = "invalid"
                    else:
                        send_prefilled(page)
                        print(f"{label}  ✔ sent (variant {variant})")
                        lead.update(status="sent", variant=str(variant), sent_at=now())
                        sent += 1
                except Exception as e:
                    print(f"{label}  ⚠️  failed: {e}")
                    lead["status"] = "failed"
                    lead["notes"] = (f"{now()} {e}"[:200] + " | " + lead["notes"]).strip(" |")

                if args.test_number:
                    break
                save_leads(rows, leads_path)
                if i == len(queue):
                    break
                if sent and sent % args.batch_size == 0:
                    pause = random.uniform(args.batch_break * 0.8, args.batch_break * 1.2)
                    print(f"☕ Long break {int(pause)} s after {sent} messages…")
                else:
                    pause = random.uniform(args.min_delay, args.max_delay)
                time.sleep(pause)

            if not args.test_number:
                print(f"\n✅ Sent {sent}. Results saved in {leads_path}")
        except KeyboardInterrupt:
            print("\nStopped. Progress so far is saved.")
        finally:
            if not args.test_number:
                save_leads(rows, leads_path)
            ctx.close()


if __name__ == "__main__":
    main()
