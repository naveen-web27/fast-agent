"""Marriage bureau: match score parts, horoscope merging, form validation, photo checks and public rate limits."""
import base64
import unittest
from datetime import date, time

from pydantic import ValidationError

from app.core.protection import rules_for
from app.features.ai_reports import rules as R
from app.features.matrimony import rules
from app.features.matrimony.schemas import Application, PersonInput, ProfileCreate
from app.features.matrimony.service import InvalidError, _image
from app.features.porutham.report import porutham_result, stars_for_rasi

TODAY = date(2026, 12, 9)


def person(**fields) -> dict:
    base = {"date_of_birth": date(1998, 5, 1), "rasi": None, "nakshatra": None, "chevvai_dosham": "unknown",
            "rahu_ketu_dosham": "unknown", "marital_status": "never_married"}
    return base | fields


def star_pair(rajju_ok: bool) -> tuple[int, int]:
    """Two stars in different (or the same) rajju groups."""
    for first in range(27):
        for second in range(27):
            if first != second and (R.RAJJU[first] != R.RAJJU[second]) == rajju_ok:
                return first, second
    raise AssertionError("no pair")


def rasi_of(star: int) -> int:
    return next(rasi for rasi in range(12) if star in stars_for_rasi(rasi))


class AgeTests(unittest.TestCase):
    def test_age_counts_birthday(self):
        self.assertEqual(rules.age_on(date(1998, 12, 10), TODAY), 27)
        self.assertEqual(rules.age_on(date(1998, 12, 9), TODAY), 28)

    def test_gap_is_positive_when_groom_is_older(self):
        self.assertEqual(rules.age_gap_years(date(1999, 1, 1), date(1995, 1, 1)), 4.0)
        self.assertLess(rules.age_gap_years(date(1995, 1, 1), date(1999, 1, 1)), 0)

    def test_gap_buckets(self):
        self.assertEqual(rules.age_part(4)["label"], "ideal")
        self.assertEqual(rules.age_part(1.5)["label"], "good")
        self.assertEqual(rules.age_part(0.3)["label"], "same_age")
        self.assertEqual(rules.age_part(9)["label"], "wide")
        self.assertEqual(rules.age_part(12)["score"], 25)
        self.assertEqual(rules.age_part(-3)["label"], "bride_older")


class PoruthamPartTests(unittest.TestCase):
    def test_uses_the_twelve_check_engine(self):
        bride_star, groom_star = star_pair(rajju_ok=True)
        bride, groom = person(nakshatra=bride_star, rasi=rasi_of(bride_star)), person(nakshatra=groom_star, rasi=rasi_of(groom_star))
        part = rules.porutham_part(bride, groom)
        expected = porutham_result(bride_star, groom_star, bride["rasi"], groom["rasi"])
        self.assertEqual(part["matched"], expected["matched"])
        self.assertEqual(part["total"], 12)
        self.assertTrue(part["rajju_ok"])
        self.assertEqual(len(part["checks"]), 12)

    def test_rajju_failure_caps_the_match(self):
        bride_star, groom_star = star_pair(rajju_ok=False)
        bride = person(nakshatra=bride_star, rasi=rasi_of(bride_star), date_of_birth=date(1999, 1, 1), district="Salem")
        groom = person(nakshatra=groom_star, rasi=rasi_of(groom_star), date_of_birth=date(1995, 6, 1), district="salem")
        part = rules.porutham_part(bride, groom)
        self.assertFalse(part["rajju_ok"])
        self.assertLessEqual(part["score"], 40)
        result = rules.match(bride, groom, TODAY)
        self.assertLessEqual(result["score"], 50)
        self.assertIn("rajju", result["warnings"])

    def test_missing_star_skips_porutham(self):
        result = rules.match(person(), person(date_of_birth=date(1994, 1, 1)), TODAY)
        self.assertIsNone(result["parts"]["porutham"])
        self.assertIn("no_star", result["warnings"])
        self.assertEqual(result["parts"]["age"]["label"], "ideal")

    def test_explanations_have_tamil_titles(self):
        checks = rules.porutham_explained(person(nakshatra=3, rasi=1), person(nakshatra=9, rasi=4), "ta")
        self.assertEqual(len(checks), 12)
        self.assertEqual(checks[0]["key"], "dina")
        self.assertIn("பொருத்தம்", checks[0]["title"])


class OtherPartTests(unittest.TestCase):
    def test_dosham_same_on_both_sides_is_good(self):
        self.assertEqual(rules.dosham_part(person(chevvai_dosham="yes"), person(chevvai_dosham="yes"))["score"], 100)
        self.assertEqual(rules.dosham_part(person(chevvai_dosham="yes"), person(chevvai_dosham="no"))["label"], "mismatch")
        self.assertIsNone(rules.dosham_part(person(), person()))

    def test_location_levels(self):
        self.assertEqual(rules.location_part({"district": "Madurai"}, {"district": " madurai"})["label"], "same_district")
        self.assertEqual(rules.location_part({"district": "Madurai", "state": "Tamil Nadu"}, {"district": "Salem", "state": "tamil nadu"})["label"], "same_state")
        self.assertIsNone(rules.location_part({}, {"district": "Salem"}))

    def test_preferences(self):
        bride = person(pref_age_min=26, pref_age_max=30, pref_castes="Any", height_cm=160)
        groom = person(caste="Mudaliar", pref_castes="mudaliar, pillai", height_cm=172, city="Chennai")
        part = rules.preference_part(bride, groom, 25, 28)
        keys = {(check["key"], check["owner"]) for check in part["checks"]}
        self.assertNotIn(("caste", "bride"), keys)  # "Any" means no caste expectation
        self.assertEqual(part["score"], 100)
        self.assertFalse(rules.preference_part(person(pref_age_max=27), groom, 25, 29)["checks"][0]["ok"])

    def test_warnings(self):
        bride = person(gothram="Kashyapa", date_of_birth=date(1994, 1, 1), chevvai_dosham="yes")
        groom = person(gothram="kashyapa", date_of_birth=date(1996, 1, 1), chevvai_dosham="no", marital_status="divorced")
        found = rules.match(bride, groom, TODAY)["warnings"]
        for warning in ("same_gothram", "bride_older", "chevvai", "marital_status"):
            self.assertIn(warning, found)

    def test_quick_match_without_birth_date(self):
        result = rules.match({"nakshatra": 3, "rasi": 1}, {"nakshatra": 9, "rasi": 4}, TODAY)
        self.assertIsNone(result["age_gap"])
        self.assertIsNone(result["parts"]["age"])
        self.assertGreater(result["score"], 0)


class HoroscopeTests(unittest.TestCase):
    def test_birth_details_give_consistent_star_and_rasi(self):
        computed = rules.horoscope_from_birth(date(1996, 3, 14), time(6, 30), 13.0827, 80.2707, "Asia/Kolkata")
        self.assertIn(computed["nakshatra"], stars_for_rasi(computed["rasi"]))
        self.assertIn(computed["pada"], (1, 2, 3, 4))
        self.assertIn(computed["chevvai_dosham"], ("yes", "no"))

    def test_family_values_win_and_mismatch_is_flagged(self):
        computed = {"rasi": 1, "nakshatra": 3, "pada": 2, "lagnam": 5, "chevvai_dosham": "no", "rahu_ketu_dosham": "yes"}
        merged = rules.merge_horoscope({"rasi": 4, "nakshatra": 9, "chevvai_dosham": "yes"}, computed)
        self.assertEqual((merged["rasi"], merged["nakshatra"], merged["lagnam"]), (4, 9, 5))
        self.assertEqual(merged["chevvai_dosham"], "yes")
        self.assertEqual(merged["rahu_ketu_dosham"], "yes")
        self.assertEqual(merged["horoscope_source"], "family")
        self.assertTrue(merged["horoscope_mismatch"])

    def test_computed_fills_everything_when_family_gave_nothing(self):
        computed = {"rasi": 1, "nakshatra": 3, "pada": 2, "lagnam": 5, "chevvai_dosham": "no", "rahu_ketu_dosham": "no"}
        merged = rules.merge_horoscope({}, computed)
        self.assertEqual(merged["horoscope_source"], "computed")
        self.assertFalse(merged["horoscope_mismatch"])
        self.assertIsNone(rules.merge_horoscope({}, None)["horoscope_source"])

    def test_dosham_source_entered_or_calculated(self):
        computed = {"rasi": 1, "nakshatra": 3, "pada": 2, "lagnam": 5, "chevvai_dosham": "yes", "rahu_ketu_dosham": "yes"}
        merged = rules.merge_horoscope({"chevvai_dosham": "no", "rahu_ketu_dosham": "unknown"}, computed)
        self.assertEqual((merged["chevvai_dosham"], merged["chevvai_source"]), ("no", "family"))
        self.assertEqual((merged["rahu_ketu_dosham"], merged["rahu_ketu_source"]), ("yes", "computed"))
        unknown = rules.merge_horoscope({"chevvai_dosham": "yes"}, None)
        self.assertEqual((unknown["chevvai_source"], unknown["rahu_ketu_source"]), ("family", None))

    def test_calculated_dosham_is_flagged_for_astrologer(self):
        calculated = rules.match(person(chevvai_dosham="yes", chevvai_source="computed"), person(), TODAY)["warnings"]
        entered = rules.match(person(chevvai_dosham="yes", chevvai_source="family"), person(), TODAY)["warnings"]
        self.assertIn("dosham_calculated", calculated)
        self.assertNotIn("dosham_calculated", entered)


class SchemaTests(unittest.TestCase):
    BASE = {"gender": "bride", "full_name": "Priya", "date_of_birth": "1999-04-12", "phone": "98765 43210"}

    def test_application_needs_consent_and_cleans_phone(self):
        with self.assertRaises(ValidationError):
            Application(**self.BASE, consent=False)
        application = Application(**self.BASE, consent=True, height_cm="", nakshatra=None)
        self.assertEqual(application.phone, "+919876543210")
        self.assertIsNone(application.height_cm)

    def test_star_must_fall_in_rasi(self):
        with self.assertRaises(ValidationError):
            Application(**self.BASE, consent=True, rasi=0, nakshatra=10)
        Application(**self.BASE, consent=True, rasi=0, nakshatra=1)

    def test_rejects_minors_unknown_fields_and_bad_age_range(self):
        with self.assertRaises(ValidationError):
            ProfileCreate(**(self.BASE | {"date_of_birth": f"{TODAY.year - 15}-01-01"}))
        with self.assertRaises(ValidationError):
            Application(**self.BASE, consent=True, status="active")
        with self.assertRaises(ValidationError):
            ProfileCreate(**self.BASE, pref_age_min=30, pref_age_max=25)

    def test_quick_person_needs_star_or_birth_details(self):
        with self.assertRaises(ValidationError):
            PersonInput(full_name="A")
        PersonInput(nakshatra=3, rasi=1)
        PersonInput(date_of_birth="1999-01-01", birth_time="06:30", birth_latitude=13.08, birth_longitude=80.27)
        with self.assertRaises(ValidationError):
            PersonInput(date_of_birth="1999-01-01", birth_time="06:30", birth_latitude=13.08, birth_longitude=80.27, birth_timezone="Foo/Bar")


class PhotoTests(unittest.TestCase):
    def test_accepts_real_images_only(self):
        jpeg = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 200).decode()
        self.assertEqual(_image(jpeg, 1000)[1], "image/jpeg")
        self.assertEqual(_image(f"data:image/jpeg;base64,{jpeg}", 1000)[1], "image/jpeg")
        with self.assertRaises(InvalidError):
            _image(base64.b64encode(b"<svg onload=alert(1)>" + b" " * 200).decode(), 1000)
        with self.assertRaises(InvalidError):
            _image(jpeg, 100)
        with self.assertRaises(InvalidError):
            _image("not base64!!", 1000)


class RateLimitTests(unittest.TestCase):
    def test_public_form_is_rate_limited(self):
        self.assertIn("matrimony-apply", {rule.name for rule in rules_for("POST", "/matrimony/applications")})
        self.assertIn("matrimony-photo", {rule.name for rule in rules_for("POST", "/matrimony/applications/abc/photos")})


if __name__ == "__main__":
    unittest.main()
