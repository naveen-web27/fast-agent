"""Pre-marriage medical check: field validation, report file checks and customer-link rate limits."""
import unittest
from datetime import date, timedelta

from pydantic import ValidationError

from app.core.protection import rules_for
from app.features.matrimony.schemas import GENDER_TESTS, Application, MedicalTest, ProfileUpdate
from app.features.matrimony.service import InvalidError, document_name, document_type

BRIDE = {"gender": "bride", "full_name": "Priya", "date_of_birth": "1999-04-12", "phone": "98765 43210"}
GROOM = BRIDE | {"gender": "groom", "full_name": "Karthik"}


class MedicalFieldTests(unittest.TestCase):
    def test_common_and_gender_tests_are_accepted(self):
        bride = ProfileUpdate(**BRIDE, medical_results={"hiv": "normal", "hbsag": "normal", "amh": "normal", "pcod": "abnormal"})
        self.assertEqual(bride.medical_results["pcod"], "abnormal")
        groom = ProfileUpdate(**GROOM, medical_results={"hiv": "normal", "semen": "normal"})
        self.assertEqual(groom.medical_results, {"hiv": "normal", "semen": "normal"})

    def test_tests_for_the_other_gender_are_rejected(self):
        with self.assertRaises(ValidationError):
            ProfileUpdate(**BRIDE, medical_results={"semen": "normal"})
        with self.assertRaises(ValidationError):
            ProfileUpdate(**GROOM, medical_results={"amh": "normal"})
        with self.assertRaises(ValidationError):
            ProfileUpdate(**GROOM, medical_results={"pcod": "normal"})

    def test_unknown_tests_and_results_are_rejected(self):
        with self.assertRaises(ValidationError):
            ProfileUpdate(**BRIDE, medical_results={"covid": "normal"})
        with self.assertRaises(ValidationError):
            ProfileUpdate(**BRIDE, medical_results={"hiv": "positive"})

    def test_test_date_cannot_be_in_the_future(self):
        with self.assertRaises(ValidationError):
            ProfileUpdate(**BRIDE, medical_tested_on=date.today() + timedelta(days=1))
        self.assertEqual(ProfileUpdate(**BRIDE, medical_tested_on=date.today()).medical_tested_on, date.today())

    def test_blank_medical_values_become_empty(self):
        profile = ProfileUpdate(**BRIDE, medical_tested_on="", medical_lab=" ", medical_notes="", blood_group="",
                                medical_check_pref="")
        self.assertIsNone(profile.medical_tested_on)
        self.assertIsNone(profile.medical_lab)
        self.assertIsNone(profile.blood_group)
        self.assertIsNone(profile.medical_check_pref)
        self.assertEqual(profile.medical_results, {})

    def test_family_form_takes_preference_and_blood_group_only(self):
        application = Application(**BRIDE, consent=True, medical_check_pref="required", blood_group="O+")
        self.assertEqual((application.medical_check_pref, application.blood_group), ("required", "O+"))
        with self.assertRaises(ValidationError):
            Application(**BRIDE, consent=True, blood_group="Z+")
        with self.assertRaises(ValidationError):
            Application(**BRIDE, consent=True, medical_results={"hiv": "normal"})

    def test_gender_tests_are_known_tests(self):
        self.assertTrue(set(GENDER_TESTS) <= set(MedicalTest.__args__))


class ReportFileTests(unittest.TestCase):
    def test_report_types_by_content(self):
        self.assertEqual(document_type(b"%PDF-1.7\n..."), "application/pdf")
        self.assertEqual(document_type(b"\xff\xd8\xff\xe0rest"), "image/jpeg")
        self.assertEqual(document_type(b"\x89PNG\r\n\x1a\nrest"), "image/png")

    def test_other_files_are_rejected(self):
        for raw in (b"<html>", b"RIFF\x00\x00\x00\x00WEBPVP8 ", b"PK\x03\x04zip"):
            with self.assertRaises(InvalidError):
                document_type(raw)

    def test_report_name_matches_real_type(self):
        self.assertEqual(document_name("Blood test.PDF", "application/pdf"), "Blood test.pdf")
        self.assertEqual(document_name("report.pdf", "image/jpeg"), "report.jpg")
        self.assertEqual(document_name("../../etc/x:y.png", "image/png"), "xy.png")
        self.assertEqual(document_name("", "application/pdf"), "medical-report.pdf")
        self.assertEqual(document_name(None, "image/png"), "medical-report.png")


class LinkRateLimitTests(unittest.TestCase):
    def test_link_lookups_are_rate_limited(self):
        for path in ("/matrimony/share/abc", "/matrimony/shared-profile/Xk3f9QaL2mZt7wRb"):
            self.assertIn("matrimony-link", {rule.name for rule in rules_for("GET", path)})

    def test_photo_requests_use_only_the_general_limit(self):
        self.assertNotIn("matrimony-link", {rule.name for rule in rules_for("GET", "/matrimony/shared-profile/abc/photos/x")})


if __name__ == "__main__":
    unittest.main()
