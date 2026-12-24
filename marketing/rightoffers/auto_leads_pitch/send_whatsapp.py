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
    DATA_DIR, DEFAULT_CATEGORIES, FIELDS, HERE, LEADS_CSV, NEW_STATUSES, WA_PROFILE_DIR, add_opt_out,
    categories_help, expand_categories, lead_matches, launch_persistent, load_leads,
    load_opt_out, normalize_phone, now, save_leads,
)

LOGGED_IN = '#pane-side, div[aria-label="Chat list"], [data-icon="new-chat-outline"]'
COMPOSE = 'footer div[contenteditable="true"][role="textbox"], footer div[contenteditable="true"]'
SEND_BTN = 'button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]'
ATTACH_BTN = ('button[title="Attach"], div[title="Attach"], button[aria-label="Attach"], '
              'span[data-icon="plus-rounded"], span[data-icon="plus"], span[data-icon="clip"]')
# "Photos & videos" accepts video too; the sticker input accepts only images, so prefer the video one.
IMAGE_INPUTS = ['input[type="file"][accept*="video"]', 'input[type="file"][accept*="image"]']
CAPTION = 'div[contenteditable="true"][aria-label*="caption" i]'
MEDIA_SEND_BTN = 'div[aria-label="Send"], button[aria-label="Send"], span[data-icon="send"], span[data-icon="wds-ic-send-filled"]'
# Signs of an outgoing message. WhatsApp renames classes now and then, so any one growing counts.
OUTGOING = [
    "div.message-out",
    '[data-id^="true_"]',
    'span[data-icon="msg-time"], span[data-icon="msg-check"], span[data-icon="msg-dblcheck"]',
]
CAPTION_LIMIT = 1000  # WhatsApp allows 1024 characters in a photo caption
DEFAULT_IMAGE = HERE / "rightoffers_poster.png"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def find_default_image() -> Path | None:
    """rightoffers_poster.png, also when Windows saved it as .png.png, .jpg or .PNG."""
    if DEFAULT_IMAGE.exists():
        return DEFAULT_IMAGE
    for f in sorted(HERE.iterdir()):
        if f.is_file() and f.name.lower().startswith("rightoffers_poster") and f.suffix.lower() in IMAGE_EXTS:
            return f
    return None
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


def outgoing_counts(page: Page) -> list[int]:
    return [page.locator(sel).count() for sel in OUTGOING]


def grew(page: Page, before: list[int]) -> bool:
    return any(now_ > was for now_, was in zip(outgoing_counts(page), before))


def compose_text(page: Page) -> str:
    return page.evaluate(
        "sel => { const els = document.querySelectorAll(sel); return els.length ? els[els.length - 1].innerText.trim() : ''; }",
        COMPOSE,
    )


def press_enter(page: Page, box_selector: str) -> None:
    try:
        page.locator(box_selector).last.press("Enter", timeout=5000)
    except Exception:
        page.keyboard.press("Enter")


def click_send(page: Page, button_selector: str, box_selector: str) -> None:
    """Click a *visible* Send button (WhatsApp keeps hidden/covered copies); otherwise press Enter in the box."""
    buttons = page.locator(button_selector)
    for i in reversed(range(buttons.count())):
        btn = buttons.nth(i)
        try:
            if btn.is_visible():
                btn.click(timeout=3000)
                return
        except Exception:
            continue
    press_enter(page, box_selector)


def send_prefilled(page: Page) -> bool:
    """Send the text already typed in the chat box. True = confirmed in the chat, False = box emptied but not confirmed."""
    deadline = time.time() + 15
    while not compose_text(page):
        if time.time() > deadline:
            raise RuntimeError("message text did not load into the chat box")
        page.wait_for_timeout(500)
    page.wait_for_timeout(random.randint(800, 1800))
    before = outgoing_counts(page)
    click_send(page, SEND_BTN, COMPOSE)

    start = time.time()
    emptied_at = None
    pressed_enter = False
    while time.time() < start + 30:
        if grew(page, before):
            page.wait_for_timeout(1500)
            return True
        if not compose_text(page):
            emptied_at = emptied_at or time.time()
            if time.time() - emptied_at > 6:
                return False
        elif not pressed_enter and time.time() - start > 5:
            press_enter(page, COMPOSE)
            pressed_enter = True
        page.wait_for_timeout(500)
    if not compose_text(page):
        return False
    raise RuntimeError("message is still in the chat box – it was not sent")


class ImageNotSent(Exception):
    """The poster could not be attached; nothing was sent yet, so the text can still go alone."""


def send_image(page: Page, image: Path, caption: str) -> bool:
    """Attach the poster and send it with `caption`. True = confirmed in the chat, False = sent but not confirmed."""
    try:
        page.locator(ATTACH_BTN).first.click(timeout=10000)
        page.wait_for_timeout(800)
        menu_item = page.get_by_text(re.compile(r"photos\s*(&|and)\s*videos", re.I)).first
        if menu_item.count():
            with page.expect_file_chooser(timeout=10000) as chooser:
                menu_item.click()
            chooser.value.set_files(str(image))
        else:
            inputs = [page.locator(sel) for sel in IMAGE_INPUTS]
            file_input = next((i for i in inputs if i.count()), None)
            if not file_input:
                raise RuntimeError("no 'Photos & videos' option in the attach menu")
            file_input.first.set_input_files(str(image))
        box = page.locator(CAPTION).last
        box.wait_for(state="visible", timeout=20000)
        if caption:
            try:
                box.click(timeout=5000)
            except Exception:
                box.focus()
            for i, line in enumerate(caption.split("\n")):
                if i:
                    page.keyboard.press("Shift+Enter")
                if line:
                    page.keyboard.insert_text(line)
        page.wait_for_timeout(random.randint(800, 1500))
        before = outgoing_counts(page)
    except Exception as e:
        print(f"   🐞 poster details saved: {save_debug(page, 'poster')}")
        for _ in range(2):
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)
        raise ImageNotSent(str(e).splitlines()[0][:150]) from e

    click_send(page, MEDIA_SEND_BTN, CAPTION)
    start = time.time()
    closed_at = None
    pressed_enter = False
    while time.time() < start + 60:
        if grew(page, before) and not page.locator(CAPTION).count():
            page.wait_for_timeout(2500)
            return True
        if not page.locator(CAPTION).count():
            # The photo screen closed, so WhatsApp took the poster; give the chat a moment to show it.
            closed_at = closed_at or time.time()
            if time.time() - closed_at > 8:
                return False
        elif not pressed_enter and time.time() - start > 5:
            press_enter(page, CAPTION)
            pressed_enter = True
        page.wait_for_timeout(500)
    if not page.locator(CAPTION).count():
        return False
    page.keyboard.press("Escape")
    raise RuntimeError("poster is still on the send screen – it was not sent")


def send_pitch(page: Page, phone: str, text: str, image: Path | None) -> tuple[str, list[str]]:
    """Send the pitch to one number. Returns ('sent' | 'invalid', notes)."""
    notes: list[str] = []

    def text_only() -> None:
        if open_chat(page, phone, text) == "invalid":
            raise RuntimeError("chat did not open for the text")
        if not send_prefilled(page):
            notes.append("text not confirmed")

    if not image:
        if open_chat(page, phone, text) == "invalid":
            return "invalid", notes
        if not send_prefilled(page):
            notes.append("not confirmed")
        return "sent", notes

    if open_chat(page, phone) == "invalid":
        return "invalid", notes
    caption = text if len(text) <= CAPTION_LIMIT else ""
    try:
        if not send_image(page, image, caption):
            notes.append("poster not confirmed")
    except ImageNotSent as e:
        print(f"   ⚠️  poster not attached ({e}); sending the text only")
        notes.append("poster not sent")
        text_only()
        return "sent", notes
    if not caption:
        text_only()
    return "sent", notes


def save_debug(page: Page, phone: str) -> str:
    """Screenshot + selector counts so a changed WhatsApp layout can be fixed. Saved under data/debug (git-ignored)."""
    folder = DATA_DIR / "debug"
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / f"{datetime.now():%Y%m%d-%H%M%S}-{phone[-4:]}"
    try:
        page.screenshot(path=str(stem.with_suffix(".png")))
    except Exception:
        pass
    checks = {"COMPOSE": COMPOSE, "SEND_BTN": SEND_BTN, "ATTACH_BTN": ATTACH_BTN, "CAPTION": CAPTION,
              **{f"OUTGOING[{i}]": sel for i, sel in enumerate(OUTGOING)}}
    lines = [f"url: {page.url.split('?')[0]}"]
    for name, sel in checks.items():
        try:
            lines.append(f"{name}: {page.locator(sel).count()}   ({sel})")
        except Exception as e:
            lines.append(f"{name}: error {e}")
    try:
        lines.append(f"chat box text length: {len(compose_text(page))}")
        icons = page.eval_on_selector_all("[data-icon]", "els => [...new Set(els.map(e => e.dataset.icon))].slice(0, 80)")
        lines.append("data-icon values: " + ", ".join(icons))
    except Exception:
        pass
    stem.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(stem) + ".png/.txt"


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
        if not lead_matches(r, args.category_words):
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
    ap.add_argument("--categories", "--category", default=DEFAULT_CATEGORIES,
                    help=f"only these shop groups / words, comma-separated, e.g. food,textile or bakery; "
                         f"'all' = no filter (default: {DEFAULT_CATEGORIES}; see --list-categories)")
    ap.add_argument("--list-categories", action="store_true", help="show the category groups and exit")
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
    if args.list_categories:
        print(categories_help())
        return
    args.category_words = expand_categories(args.categories)

    leads_path = Path(args.leads)
    rows = load_leads(leads_path)
    templates = load_templates(Path(args.templates))
    if not templates:
        sys.exit("No message templates found.")
    opt_out = load_opt_out()
    if not 0 <= args.variant <= len(templates):
        sys.exit(f"--variant must be 1–{len(templates)} (message_templates.txt has {len(templates)} messages).")
    image = None
    if args.image and not args.no_image:
        image = Path(args.image).expanduser().resolve()
        if not image.exists():
            sys.exit(f"Image not found: {image}")
    elif not args.no_image:
        image = find_default_image()
    if image:
        print(f"🖼️  Poster: {image}")
    elif args.no_image:
        print("Poster: off (--no-image), text only")
    else:
        pics = [f.name for f in sorted(HERE.iterdir()) if f.suffix.lower() in IMAGE_EXTS]
        print("⚠️  NO POSTER FOUND – sending text only.")
        print(f"   Put the poster here: {DEFAULT_IMAGE}")
        print(f"   Image files in that folder now: {', '.join(pics) if pics else 'none'}")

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
        print(f"Categories: {args.categories}")
        print(f"{len(queue)} shops to message (sent today: {sent_today(rows)}/{args.daily_cap}).")

    if args.dry_run:
        for lead in queue:
            v, text = render(templates, lead, args.sender_name, args.variant)
            how = "text only" if not image else ("poster + caption" if len(text) <= CAPTION_LIMIT else "poster, then text")
            print(f"\n──── {lead['name']}  +{lead['phone']}  (variant {v}, {how}, {len(text)} chars) ────\n{text}")
        return
    if not queue and not args.check_replies:
        print("Nothing to send. Run find_leads.py first or relax the filters (e.g. --categories all).")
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
                    result, notes = send_pitch(page, lead["phone"], text, image)
                    if result == "invalid":
                        print(f"{label}  ✖ not on WhatsApp")
                        lead["status"] = "invalid"
                    else:
                        extra = f"  ({', '.join(notes)} – check this chat on your phone)" if notes else ""
                        print(f"{label}  ✔ sent (variant {variant}){extra}")
                        lead.update(status="sent", variant=str(variant), sent_at=now())
                        if notes:
                            lead["notes"] = (", ".join(notes) + " | " + lead["notes"]).strip(" |")
                        sent += 1
                except Exception as e:
                    print(f"{label}  ⚠️  failed: {e}")
                    print(f"   🐞 details saved: {save_debug(page, lead['phone'])}")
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
