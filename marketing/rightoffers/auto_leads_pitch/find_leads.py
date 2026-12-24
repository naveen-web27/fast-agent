"""Find local shops for a PIN code on Google Maps and save them to data/leads.csv.

Usage:
    .venv/bin/python find_leads.py 637101                          # food shops (default)
    .venv/bin/python find_leads.py 637101 --categories textile     # one group
    .venv/bin/python find_leads.py 637101 --categories "food,textile,saree shop" --max-per-category 30
    .venv/bin/python find_leads.py --list-categories               # show all groups
"""

from __future__ import annotations

import argparse
import random
import re
import time
from urllib.parse import quote

from playwright.sync_api import Page, TimeoutError as PWTimeout, sync_playwright

from common import (
    DEFAULT_CATEGORIES, LEADS_CSV, all_category_words, categories_help, expand_categories, lead_key,
    launch_browser, load_leads, normalize_phone, now, save_leads,
)

PLACE_ID_RE = re.compile(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)")


def place_id(url: str) -> str:
    m = PLACE_ID_RE.search(url)
    return m.group(1) if m else url.split("?")[0]


def with_hl(url: str) -> str:
    return url + ("&" if "?" in url else "?") + "hl=en"


def collect_place_links(page: Page, max_results: int) -> list[str]:
    """Scroll the results panel until enough places are loaded or the list ends."""
    try:
        page.wait_for_selector('div[role="feed"]', timeout=15000)
    except PWTimeout:
        # Google opened a single place directly instead of a list.
        return [page.url] if "/maps/place/" in page.url else []

    feed = page.locator('div[role="feed"]')
    stale = 0
    last = 0
    while True:
        links = page.eval_on_selector_all(
            'div[role="feed"] a[href*="/maps/place/"]', "as => as.map(a => a.href)"
        )
        if len(links) >= max_results or page.locator("text=reached the end of the list").count():
            break
        stale = stale + 1 if len(links) == last else 0
        if stale >= 4:
            break
        last = len(links)
        feed.evaluate("el => el.scrollBy(0, el.scrollHeight)")
        page.wait_for_timeout(random.randint(1200, 2200))
    return list(dict.fromkeys(links))[:max_results]


def extract_place(page: Page) -> dict:
    page.wait_for_selector("h1", timeout=15000)
    page.wait_for_timeout(random.randint(1200, 2000))
    return page.evaluate(
        """() => {
          const q = s => document.querySelector(s);
          const attr = (s, a) => (q(s)?.getAttribute(a) || '').trim();
          let rating = '', reviews = '';
          const f7 = q('div.F7nice')?.innerText || '';
          const m = f7.match(/([0-9][.,][0-9])\\s*\\(([0-9.,]+)\\)/);
          if (m) { rating = m[1].replace(',', '.'); reviews = m[2].replace(/[.,]/g, ''); }
          return {
            name: (q('h1')?.textContent || '').trim(),
            phone: attr('button[data-item-id^="phone:tel:"]', 'data-item-id').replace('phone:tel:', ''),
            address: attr('button[data-item-id="address"]', 'aria-label').replace(/^Address:\\s*/, ''),
            website: attr('a[data-item-id="authority"]', 'href'),
            category: (q('button[jsaction*="category"]')?.textContent || '').trim(),
            rating, reviews,
          };
        }"""
    )


def area_from_address(address: str, pincode: str) -> str:
    """'..., Arasiramani, Tamil Nadu 637101' -> 'Arasiramani'."""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    for i, part in enumerate(parts):
        if re.search(r"\b\d{6}\b", part) or "Tamil Nadu" in part:
            if i > 0:
                return parts[i - 1]
    return parts[-2] if len(parts) >= 2 else ""


def merge(rows: list[dict], new: dict) -> bool:
    """Add a lead if it is not already in the CSV. Existing status/notes are kept."""
    key = lead_key(new)
    for row in rows:
        if lead_key(row) == key or (new["place_id"] and row["place_id"] == new["place_id"]):
            return False
    rows.append(new)
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pincode", nargs="?")
    ap.add_argument("--categories", "--category", default=DEFAULT_CATEGORIES,
                    help=f"group names and/or search words, comma-separated (default: {DEFAULT_CATEGORIES}; "
                         "see --list-categories)")
    ap.add_argument("--list-categories", action="store_true", help="show the category groups and exit")
    ap.add_argument("--max-per-category", type=int, default=40)
    ap.add_argument("--hot-reviews", type=int, default=20, help="fewer reviews than this = hot lead")
    ap.add_argument("--keep-no-phone", action="store_true", help="also save shops without a phone number")
    ap.add_argument("--headless", action="store_true", help="hide the browser (Google blocks this more often)")
    args = ap.parse_args()
    if args.list_categories:
        print(categories_help())
        return
    if not args.pincode:
        ap.error("give a PIN code, e.g. find_leads.py 637101")

    pincode = args.pincode.strip()
    categories = expand_categories(args.categories) or all_category_words()
    print(f"Categories ({args.categories}): {', '.join(categories)}")
    rows = load_leads()
    known = {r["place_id"] for r in rows if r["place_id"]}
    added_total = 0

    with sync_playwright() as pw:
        browser = launch_browser(pw, args.headless)
        ctx = browser.new_context(locale="en-IN", viewport={"width": 1280, "height": 900})
        search = ctx.new_page()
        detail = ctx.new_page()

        for cat in categories:
            url = f"https://www.google.com/maps/search/{quote(f'{cat} near {pincode}')}?hl=en"
            print(f"\n🔎 {cat} near {pincode}")
            try:
                search.goto(url, wait_until="domcontentloaded", timeout=45000)
                links = collect_place_links(search, args.max_per_category)
            except Exception as e:  # keep going with the next category
                print(f"   ⚠️  search failed: {e}")
                continue
            print(f"   {len(links)} places listed")

            added = 0
            for link in links:
                pid = place_id(link)
                if pid in known:
                    continue
                known.add(pid)
                try:
                    detail.goto(with_hl(link), wait_until="domcontentloaded", timeout=45000)
                    info = extract_place(detail)
                except Exception as e:
                    print(f"   ⚠️  skipped a place: {e.__class__.__name__}")
                    continue
                if not info["phone"] and not args.keep_no_phone:
                    continue
                phone, is_mobile = normalize_phone(info["phone"])
                reviews = int(info["reviews"] or 0)
                lead = {
                    "phone": phone,
                    "name": info["name"],
                    "category": info["category"],
                    "search_category": cat,
                    "address": info["address"],
                    "area": area_from_address(info["address"], pincode),
                    "pincode": pincode,
                    "pincode_match": "yes" if pincode in info["address"] else "no",
                    "rating": info["rating"],
                    "reviews": info["reviews"],
                    "website": info["website"],
                    "maps_url": link.split("?")[0],
                    "place_id": pid,
                    "is_mobile": "yes" if is_mobile else "no",
                    "hot_lead": "yes" if (not info["website"] or reviews < args.hot_reviews) else "no",
                    "found_at": now(),
                    "status": "new",
                }
                if merge(rows, lead):
                    added += 1
                    flag = "📱" if is_mobile else "☎️ "
                    print(f"   + {flag} {lead['name'][:40]:40} {phone}  {lead['area']}")
                time.sleep(random.uniform(0.8, 2.0))

            save_leads(rows)
            added_total += added
            print(f"   saved {added} new leads")
            time.sleep(random.uniform(2, 4))

        browser.close()

    mobiles = sum(1 for r in rows if r["is_mobile"] == "yes" and r["pincode"] == pincode)
    print(f"\n✅ Done. {added_total} new leads → {LEADS_CSV}")
    print(f"   {mobiles} mobile numbers for {pincode} ready for WhatsApp.")


if __name__ == "__main__":
    main()
