"""Shared helpers: lead CSV storage, phone normalisation, browser launch."""

from __future__ import annotations

import csv
import re
import sys
import time
from datetime import datetime
from pathlib import Path

# Windows terminals with an old code page crash on emoji output; print a "?" instead.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
LEADS_CSV = DATA_DIR / "leads.csv"
OPT_OUT_TXT = DATA_DIR / "opt_out.txt"
WA_PROFILE_DIR = DATA_DIR / "wa-profile"

FIELDS = [
    "phone", "name", "category", "search_category", "address", "area", "pincode",
    "pincode_match", "rating", "reviews", "website", "maps_url", "place_id",
    "is_mobile", "hot_lead", "found_at", "status", "variant", "sent_at", "notes",
]

# Statuses the sender treats as "never contacted".
NEW_STATUSES = {"", "new"}

# Shop groups for --categories. Each word is a Google Maps search ("<word> near <pincode>").
# Mix group names and your own words: --categories "food,textile,saree shop". "all" = every group.
CATEGORY_GROUPS = {
    "food": ["restaurant", "biryani hotel", "bakery", "sweet shop", "tea shop", "juice shop",
             "ice cream shop", "fast food", "mess", "caterers"],
    "textile": ["textile shop", "saree shop", "readymade showroom", "kids wear shop", "mens wear shop"],
    "mobile": ["mobile shop", "electronics shop", "computer shop"],
    "grocery": ["supermarket", "grocery store", "departmental store", "fruit shop"],
    "beauty": ["beauty parlour", "salon", "bridal makeup"],
    "jewellery": ["jewellery shop", "fancy store", "gift shop"],
    "home": ["furniture shop", "hardware shop", "electrical shop", "paint shop"],
    "others": ["footwear shop", "optical shop", "stationery shop", "bike showroom"],
}
DEFAULT_CATEGORIES = "food"


def expand_categories(text: str) -> list[str] | None:
    """'food,saree shop' -> search words. None = no filter ('all' when sending)."""
    words: list[str] = []
    for part in (p.strip().lower() for p in (text or "").split(",")):
        if not part:
            continue
        if part == "all":
            return None
        words.extend(CATEGORY_GROUPS.get(part, [part]))
    return list(dict.fromkeys(words))


def all_category_words() -> list[str]:
    return list(dict.fromkeys(w for ws in CATEGORY_GROUPS.values() for w in ws))


def lead_matches(lead: dict, words: list[str] | None) -> bool:
    """True if the lead was found with one of these search words or its Google category contains one."""
    if words is None:
        return True
    searched = lead.get("search_category", "").lower()
    google_cat = lead.get("category", "").lower()
    return any(w == searched or w in google_cat or w in searched for w in words)


def categories_help() -> str:
    lines = ["Category groups (use the group name, your own words, or both, comma-separated):"]
    lines += [f"  {name:<10} {', '.join(words)}" for name, words in CATEGORY_GROUPS.items()]
    lines.append(f"  {'all':<10} every group above")
    lines.append(f"Default: {DEFAULT_CATEGORIES}")
    return "\n".join(lines)


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalize_phone(raw: str) -> tuple[str, bool]:
    """Return (phone_for_whatsapp, is_mobile). Indian mobiles become 91XXXXXXXXXX."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0091"):
        digits = digits[2:]
    if len(digits) == 12 and digits.startswith("91"):
        local = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        local = digits[1:]
    elif len(digits) == 10:
        local = digits
    else:
        return digits, False
    if local[0] in "6789":
        return "91" + local, True
    # Landline with STD code (e.g. 04287 xxxxxx): usually not on WhatsApp.
    return "0" + local, False


def lead_key(row: dict) -> str:
    return row.get("phone") or row.get("place_id") or row.get("maps_url", "")


def load_leads(path: Path = LEADS_CSV) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [{k: (r.get(k) or "") for k in FIELDS} for r in csv.DictReader(f)]


def save_leads(rows: list[dict], path: Path = LEADS_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    # utf-8-sig (BOM) so Excel on Windows shows Tamil names correctly.
    with tmp.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    # Windows locks a CSV that is open in Excel: wait for it to be closed instead of losing progress.
    warned = False
    deadline = time.time() + 300
    while True:
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if time.time() > deadline:
                raise
            if not warned:
                print(f"⚠️  {path.name} is open in another program (Excel?). Close it; saving will retry…")
                warned = True
            time.sleep(3)


def load_opt_out(path: Path = OPT_OUT_TXT) -> set[str]:
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(normalize_phone(line)[0])
    return out


def add_opt_out(phone: str, path: Path = OPT_OUT_TXT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{phone}  # {now()}\n")


def launch_browser(pw, headless: bool):
    """Prefer the installed Google Chrome; fall back to Playwright's Chromium."""
    try:
        return pw.chromium.launch(channel="chrome", headless=headless)
    except Exception:
        return pw.chromium.launch(headless=headless)


def launch_persistent(pw, user_data_dir: Path, headless: bool = False):
    """Browser profile kept on disk so the WhatsApp Web login survives between runs."""
    user_data_dir.mkdir(parents=True, exist_ok=True)
    opts = {"headless": headless, "viewport": {"width": 1280, "height": 860}, "locale": "en-IN"}
    try:
        return pw.chromium.launch_persistent_context(str(user_data_dir), channel="chrome", **opts)
    except Exception:
        return pw.chromium.launch_persistent_context(str(user_data_dir), **opts)
