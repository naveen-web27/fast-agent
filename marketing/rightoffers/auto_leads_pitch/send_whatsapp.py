"""Send the RightOffers pitch to shops in data/leads.csv through WhatsApp Web.

The numbers do not need to be saved as contacts. The first run opens WhatsApp Web: scan the QR code
with your phone (WhatsApp → Linked devices). The login is kept in data/wa-profile for later runs.

Usage:
    .venv/bin/python send_whatsapp.py --dry-run                   # preview messages, sends nothing
    .venv/bin/python send_whatsapp.py --test-number 9198xxxxxxxx  # send one sample to yourself
    .venv/bin/python send_whatsapp.py --pincode 637101 --limit 20 # send for real
    .venv/bin/python send_whatsapp.py --pincode 637101 --variant 4 # always send message block 4

If rightoffers_poster.png is in this folder, it is sent with every message (the message becomes the photo caption).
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
ATTACH_BTN = ('button[title="Attach"], div[title="Attach"], button[aria-label="Attach"], '
              'span[data-icon="plus-rounded"], span[data-icon="plus"], span[data-icon="clip"]')
IMAGE_INPUT = 'input[type="file"][accept*="image"]'
CAPTION = 'div[contenteditable="true"][aria-label*="caption" i]'
MEDIA_SEND_BTN = 'div[aria-label="Send"], button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]'
CAPTION_LIMIT = 1000  # WhatsApp allows 1024 characters in a photo caption
DEFAULT_IMAGE = HERE / "rightoffers_poster.png"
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


def render(templates: list[str], lead: dict, sender: str, variant: int = 0) -> tuple[int, str]:
    """variant 0 = pick a random block; otherwise use block number `variant` (1-based)."""
    idx = variant - 1 if variant else random.randrange(len(templates))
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


class ImageNotSent(Exception):
    """The poster could not be attached; nothing was sent yet, so the text can still go alone."""


def send_image(page: Page, image: Path, caption: str) -> None:
    """Attach the poster in the open chat and send it, with `caption` as the photo caption."""
    try:
        page.locator(ATTACH_BTN).first.click(timeout=10000)
        page.wait_for_timeout(800)
        file_input = page.locator(IMAGE_INPUT)
        if file_input.count():
            file_input.first.set_input_files(str(image))
        else:
            with page.expect_file_chooser(timeout=10000) as chooser:
                page.get_by_text(re.compile(r"photos\s*(&|and)\s*videos", re.I)).first.click()
            chooser.value.set_files(str(image))
        box = page.locator(CAPTION).last
        box.wait_for(state="visible", timeout=20000)
        if caption:
            box.click()
            for i, line in enumerate(caption.split("\n")):
                if i:
                    page.keyboard.press("Shift+Enter")
                if line:
                    page.keyboard.insert_text(line)
        page.wait_for_timeout(random.randint(800, 1500))
        before = page.locator("div.message-out").count()
    except Exception as e:
        for _ in range(2):
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)
        raise ImageNotSent(str(e).splitlines()[0][:150]) from e

    page.locator(MEDIA_SEND_BTN).last.click()
    deadline = time.time() + 60
    while time.time() < deadline:
        if page.locator("div.message-out").count() > before and not page.locator(CAPTION).count():
            page.wait_for_timeout(2500)
            return
        page.wait_for_timeout(500)
    raise RuntimeError("could not confirm the poster was sent – check this chat before retrying")


def send_pitch(page: Page, phone: str, text: str, image: Path | None) -> str:
    """Send the pitch to one number. Returns 'sent', 'sent-text-only' or 'invalid'."""
    if not image:
        if open_chat(page, phone, text) == "invalid":
            return "invalid"
        send_prefilled(page)
        return "sent"

    if open_chat(page, phone) == "invalid":
        return "invalid"
    caption = text if len(text) <= CAPTION_LIMIT else ""
    try:
        send_image(page, image, caption)
    except ImageNotSent as e:
        print(f"   ⚠️  poster not attached ({e}); sending the text only")
        open_chat(page, phone, text)
        send_prefilled(page)
        return "sent-text-only"
    if not caption:
        open_chat(page, phone, text)
        send_prefilled(page)
    return "sent"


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
    ap.add_argument("--variant", type=int, default=0,
                    help="always use this message block (1 = first in message_templates.txt); default: random")
    ap.add_argument("--image", help=f"poster to send with the message (default: {DEFAULT_IMAGE.name} if it exists)")
    ap.add_argument("--no-image", action="store_true", help="send the text only, even if the poster exists")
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
    if not 0 <= args.variant <= len(templates):
        sys.exit(f"--variant must be 1–{len(templates)} (message_templates.txt has {len(templates)} messages).")
    image = None
    if not args.no_image:
        image = Path(args.image).expanduser().resolve() if args.image else DEFAULT_IMAGE
        if not image.exists():
            if args.image:
                sys.exit(f"Image not found: {image}")
            image = None
    print(f"Poster: {image.name if image else 'none (text only)'}")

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
            v, text = render(templates, lead, args.sender_name, args.variant)
            how = "text only" if not image else ("poster + caption" if len(text) <= CAPTION_LIMIT else "poster, then text")
            print(f"\n──── {lead['name']}  +{lead['phone']}  (variant {v}, {how}, {len(text)} chars) ────\n{text}")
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
                variant, text = render(templates, lead, args.sender_name, args.variant)
                label = f"[{i}/{len(queue)}] {lead['name'][:35]:35} +{lead['phone']}"
                try:
                    result = send_pitch(page, lead["phone"], text, image)
                    if result == "invalid":
                        print(f"{label}  ✖ not on WhatsApp")
                        lead["status"] = "invalid"
                    else:
                        extra = " – text only, poster failed" if result == "sent-text-only" else ""
                        print(f"{label}  ✔ sent (variant {variant}){extra}")
                        lead.update(status="sent", variant=str(variant), sent_at=now())
                        if extra:
                            lead["notes"] = ("poster not sent | " + lead["notes"]).strip(" |")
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
