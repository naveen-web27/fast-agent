"""Pure matching rules for the marriage bureau: horoscope from birth details, age gap, dosham, location and
preference checks combined into one broker-friendly match score. No database or FastAPI code."""
from __future__ import annotations

import time as clock
from datetime import date, time

from app.features.porutham import engine as E
from app.features.porutham import report

GENDERS = ("bride", "groom")
# Weights of each part of the overall score; parts without data are left out and the rest re-weighted.
WEIGHTS = {"porutham": 45, "age": 20, "dosham": 10, "location": 10, "preferences": 15}
# Commonly treated as "must have" by Tamil families and astrologers.
KEY_PORUTHAMS = ("dina", "gana", "yoni", "rasi", "rajju")
ANY_WORDS = {"any", "all", "no preference", "no bar", "ethuvanalum", "எதுவானாலும்"}


def age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def age_gap_years(bride_birth: date, groom_birth: date) -> float:
    """Positive when the groom is older (the usual expectation)."""
    return round((bride_birth - groom_birth).days / 365.2425, 1)


def horoscope_from_birth(birth_date: date, birth_time: time, latitude: float, longitude: float, timezone: str,
                         now_ms: float | None = None) -> dict:
    """Rasi, nakshatra, pada and lagnam (zero-based) plus chevvai and rahu-ketu dosham from birth details."""
    chart = E.chart({"birth_date": birth_date.isoformat(), "birth_time": birth_time.strftime("%H:%M:%S"),
                     "latitude": latitude, "longitude": longitude, "timezone": timezone})
    moon = chart["planets"]["Moon"]
    person = E.analyse_person(chart, clock.time() * 1000 if now_ms is None else now_ms)
    return {"rasi": moon["sign"], "nakshatra": moon["star"], "pada": moon["pada"], "lagnam": chart["lagna"]["sign"],
            "chevvai_dosham": "yes" if person["chevvai"]["dosha"] else "no",
            "rahu_ketu_dosham": "yes" if person["rahu_ketu"]["dosha"] else "no"}


DOSHAM_KEYS = ("chevvai_dosham", "rahu_ketu_dosham")
DOSHAM_SOURCE = {"chevvai_dosham": "chevvai_source", "rahu_ketu_dosham": "rahu_ketu_source"}


def merge_horoscope(entered: dict, computed: dict | None) -> dict:
    """Family-entered star details win (their jathagam is what other families compare); computed values fill gaps.
    `horoscope_mismatch` flags a family rasi/star that differs from the calculation so the broker re-checks the jathagam.
    Each dosham records whether it was entered (`family`) or calculated (`computed`): a calculated dosham is only a
    pointer to check with an astrologer, not a verdict."""
    merged = {key: entered.get(key) for key in ("rasi", "nakshatra", "pada", "lagnam")}
    doshas = {key: entered.get(key) or "unknown" for key in DOSHAM_KEYS}
    sources = {DOSHAM_SOURCE[key]: "family" if doshas[key] != "unknown" else None for key in DOSHAM_KEYS}
    if computed is None:
        source = "family" if merged["nakshatra"] is not None else None
        return {**merged, **doshas, **sources, "horoscope_source": source, "horoscope_mismatch": False}
    mismatch = any(merged[key] is not None and merged[key] != computed[key] for key in ("rasi", "nakshatra"))
    family = merged["nakshatra"] is not None
    for key in merged:
        if merged[key] is None:
            merged[key] = computed[key]
    for key in DOSHAM_KEYS:
        if doshas[key] == "unknown":
            doshas[key], sources[DOSHAM_SOURCE[key]] = computed[key], "computed"
    return {**merged, **doshas, **sources, "horoscope_source": "family" if family else "computed", "horoscope_mismatch": mismatch}


def age_part(gap: float) -> dict:
    if 2 <= gap <= 6:
        return {"score": 100, "label": "ideal"}
    if 1 <= gap < 2 or 6 < gap <= 8:
        return {"score": 80, "label": "good"}
    if 0 <= gap < 1:
        return {"score": 65, "label": "same_age"}
    if 8 < gap <= 10:
        return {"score": 50, "label": "wide"}
    if gap > 10:
        return {"score": 25, "label": "too_wide"}
    return {"score": 40 if gap >= -1 else 10, "label": "bride_older"}


def dosham_part(bride: dict, groom: dict) -> dict | None:
    scores = []
    for key in ("chevvai_dosham", "rahu_ketu_dosham"):
        first, second = bride.get(key) or "unknown", groom.get(key) or "unknown"
        if "unknown" in (first, second):
            continue
        scores.append(100 if first == second else 20)
    if not scores:
        return None
    return {"score": round(sum(scores) / len(scores)), "label": "balanced" if min(scores) == 100 else "mismatch"}


def _same(first: str | None, second: str | None) -> bool:
    return bool(first and second and first.strip().lower() == second.strip().lower())


def location_part(bride: dict, groom: dict) -> dict | None:
    if _same(bride.get("district"), groom.get("district")) or _same(bride.get("city"), groom.get("city")):
        return {"score": 100, "label": "same_district"}
    if _same(bride.get("state"), groom.get("state")):
        return {"score": 75, "label": "same_state"}
    if _same(bride.get("country"), groom.get("country")):
        return {"score": 55, "label": "same_country"}
    if not (bride.get("district") or bride.get("state")) or not (groom.get("district") or groom.get("state")):
        return None
    return {"score": 35, "label": "far"}


def _wanted(listed: str | None) -> list[str]:
    words = [word.strip().lower() for word in (listed or "").replace("/", ",").split(",") if word.strip()]
    return [] if any(word in ANY_WORDS for word in words) else words


def _place_fits(wanted: list[str], person: dict) -> bool:
    places = " ".join(str(person.get(key) or "") for key in ("city", "district", "state", "country", "work_location")).lower()
    return any(word in places for word in wanted)


def preference_part(bride: dict, groom: dict, bride_age: int, groom_age: int) -> dict:
    """Does each family's stated expectation fit the other person? Returns the checks that could be evaluated."""
    checks = []
    for owner, me, other, other_age in (("bride", bride, groom, groom_age), ("groom", groom, bride, bride_age)):
        low, high = me.get("pref_age_min"), me.get("pref_age_max")
        if low is not None or high is not None:
            checks.append({"key": "age", "owner": owner, "ok": (low is None or other_age >= low) and (high is None or other_age <= high)})
        castes = _wanted(me.get("pref_castes"))
        if castes and other.get("caste"):
            community = f"{other.get('caste') or ''} {other.get('sub_caste') or ''}".lower()
            checks.append({"key": "caste", "owner": owner, "ok": any(word in community for word in castes)})
        places = _wanted(me.get("pref_locations"))
        if places:
            checks.append({"key": "location", "owner": owner, "ok": _place_fits(places, other)})
    if bride.get("height_cm") and groom.get("height_cm"):
        checks.append({"key": "height", "owner": "both", "ok": groom["height_cm"] >= bride["height_cm"]})
    if not checks:
        return {"score": None, "checks": []}
    return {"score": round(100 * sum(check["ok"] for check in checks) / len(checks)), "checks": checks}


def porutham_part(bride: dict, groom: dict) -> dict | None:
    if any(person.get(key) is None for person in (bride, groom) for key in ("nakshatra", "rasi")):
        return None
    result = report.porutham_result(bride["nakshatra"], groom["nakshatra"], bride["rasi"], groom["rasi"])
    passed = {check["key"]: check["matches"] for check in result["checks"]}
    score = round(100 * result["matched"] / result["total"])
    if result["rajju_fails"]:
        score = min(score, 40)
    return {"score": score, "matched": result["matched"], "total": result["total"], "level": result["level"],
            "rajju_ok": not result["rajju_fails"], "key_missing": [key for key in KEY_PORUTHAMS if not passed[key]],
            "checks": [{"key": check["key"], "ok": check["matches"]} for check in result["checks"]]}


def warnings(bride: dict, groom: dict, gap: float | None, porutham: dict | None) -> list[str]:
    found = []
    if porutham and not porutham["rajju_ok"]:
        found.append("rajju")
    if bride.get("nakshatra") is not None and bride.get("nakshatra") == groom.get("nakshatra"):
        found.append("same_star")
    if _same(bride.get("gothram"), groom.get("gothram")):
        found.append("same_gothram")
    if gap is not None and gap < 0:
        found.append("bride_older")
    if (bride.get("marital_status") == "never_married") != (groom.get("marital_status") == "never_married"):
        found.append("marital_status")
    doshas = (bride.get("chevvai_dosham"), groom.get("chevvai_dosham"))
    if "yes" in doshas and "no" in doshas:
        found.append("chevvai")
    if any(person.get(key) == "yes" and person.get(DOSHAM_SOURCE[key]) == "computed" for person in (bride, groom) for key in DOSHAM_KEYS):
        found.append("dosham_calculated")
    if bride.get("horoscope_mismatch") or groom.get("horoscope_mismatch"):
        found.append("recheck_jathagam")
    if porutham is None:
        found.append("no_star")
    return found


def verdict(score: int) -> str:
    return "excellent" if score >= 75 else "good" if score >= 55 else "low"


def match(bride: dict, groom: dict, today: date) -> dict:
    """Overall score (0-100) and the parts it is built from. `bride`/`groom` are plain profile dicts; a quick check
    may leave out the date of birth, which skips the age and preference parts."""
    births = bride.get("date_of_birth"), groom.get("date_of_birth")
    known = all(births)
    bride_age, groom_age = (age_on(births[0], today), age_on(births[1], today)) if known else (None, None)
    gap = age_gap_years(*births) if known else None
    parts = {"porutham": porutham_part(bride, groom), "age": dict(age_part(gap), gap=gap) if known else None,
             "dosham": dosham_part(bride, groom), "location": location_part(bride, groom),
             "preferences": preference_part(bride, groom, bride_age, groom_age) if known else None}
    scored = {key: part["score"] for key, part in parts.items() if part and part.get("score") is not None}
    weight = sum(WEIGHTS[key] for key in scored)
    score = round(sum(WEIGHTS[key] * value for key, value in scored.items()) / weight) if weight else 0
    # Most families stop at a Rajju dosham, so it can never look like a good match.
    if parts["porutham"] and not parts["porutham"]["rajju_ok"]:
        score = min(score, 50)
    return {"score": score, "verdict": verdict(score), "bride_age": bride_age, "groom_age": groom_age, "age_gap": gap,
            "parts": parts, "warnings": warnings(bride, groom, gap, parts["porutham"])}


def porutham_explained(bride: dict, groom: dict, language: str) -> list[dict]:
    """The 12 checks with the same Tamil/English names and explanations as the public porutham report."""
    people = [{"name": person.get("full_name") or report.DEFAULT_NAMES[role], "rasi": person["rasi"], "nakshatra": person["nakshatra"]}
              for role, person in (("bride", bride), ("groom", groom))]
    result = report.porutham_result(people[0]["nakshatra"], people[1]["nakshatra"], people[0]["rasi"], people[1]["rasi"])
    block = next(block for block in report.rasi_blocks(people[0], people[1], result, language) if block["type"] == "items")
    return [{"key": check["key"], "ok": check["matches"], "title": entry["title"], "text": " ".join(entry["paragraphs"]),
             "note": entry["small"]} for check, entry in zip(result["checks"], block["items"])]


def has_birth_details(person: dict) -> bool:
    keys = ("date_of_birth", "birth_time", "birth_latitude", "birth_longitude")
    return all(person.get(key) is not None for key in keys) and bool(person.get("birth_timezone"))


def computed_horoscope(person: dict) -> dict | None:
    """Horoscope from the person's saved birth details, or None when they are incomplete or the local time is invalid
    (e.g. a daylight-saving gap abroad)."""
    if not has_birth_details(person):
        return None
    try:
        return horoscope_from_birth(person["date_of_birth"], person["birth_time"], person["birth_latitude"],
                                    person["birth_longitude"], person["birth_timezone"])
    except ValueError:
        return None


def jathagam_summary(bride: dict, groom: dict, now_ms: float | None = None) -> dict | None:
    """Kattam (full chart) checks beyond star porutham: chevvai, rahu-ketu, papa samyam and dasa sandhi."""
    if not (has_birth_details(bride) and has_birth_details(groom)):
        return None

    def chart(person: dict) -> dict:
        return E.chart({"birth_date": person["date_of_birth"].isoformat(), "birth_time": person["birth_time"].strftime("%H:%M:%S"),
                        "latitude": person["birth_latitude"], "longitude": person["birth_longitude"], "timezone": person["birth_timezone"]})

    try:
        pair = E.analyse_pair(chart(bride), chart(groom), clock.time() * 1000 if now_ms is None else now_ms)
    except ValueError:
        return None
    return {"level": pair["level"], "failures": pair["failures"],
            "checks": [{"key": check["key"], "ok": check["ok"]} for check in pair["checks"]],
            "papa": {"bride": pair["bride"]["papa"]["total"], "groom": pair["groom"]["papa"]["total"]}}
