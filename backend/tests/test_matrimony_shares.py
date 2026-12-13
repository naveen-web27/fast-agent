"""Customer shortlist links: per-profile link codes, link status, customer field whitelist, ZIP naming and request limits."""
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from pydantic import ValidationError

from app.features.matrimony import shares
from app.features.matrimony.schemas import SharedProfile, ShareCreate, ShortlistIds

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)


def share(**fields) -> SimpleNamespace:
    base = {"revoked_at": None, "expires_at": NOW + timedelta(days=1), "view_limit": None, "view_count": 0}
    return SimpleNamespace(**(base | fields))


class ProfileRefTests(unittest.TestCase):
    def test_ref_is_url_safe_and_long_enough(self):
        ref = shares.new_ref()
        self.assertRegex(ref, r"^[A-Za-z0-9_-]{16,}$")

    def test_refs_are_random(self):
        self.assertEqual(len({shares.new_ref() for _ in range(200)}), 200)


class ShareStatusTests(unittest.TestCase):
    def test_active_link(self):
        self.assertEqual(shares.share_status(share(), NOW), "active")

    def test_revoked_wins_over_everything(self):
        self.assertEqual(shares.share_status(share(revoked_at=NOW, expires_at=NOW - timedelta(days=1)), NOW), "revoked")

    def test_expired_when_past_expiry(self):
        self.assertEqual(shares.share_status(share(expires_at=NOW), NOW), "expired")

    def test_view_limit_reached(self):
        self.assertEqual(shares.share_status(share(view_limit=3, view_count=3), NOW), "view_limit")
        self.assertEqual(shares.share_status(share(view_limit=3, view_count=2), NOW), "active")

    def test_no_view_limit_means_unlimited(self):
        self.assertEqual(shares.share_status(share(view_limit=None, view_count=10_000), NOW), "active")


class ArchiveNameTests(unittest.TestCase):
    def test_folder_uses_code_and_name(self):
        profile = SimpleNamespace(profile_no=1001, full_name="Meena K")
        self.assertEqual(shares.archive_folder(profile), "TM1001 Meena K")

    def test_folder_strips_path_characters(self):
        profile = SimpleNamespace(profile_no=1002, full_name='A/B:C*"D"')
        self.assertEqual(shares.archive_folder(profile), "TM1002 ABCD")

    def test_folder_keeps_tamil_letters(self):
        profile = SimpleNamespace(profile_no=1003, full_name="மீனா")
        self.assertEqual(shares.archive_folder(profile), "TM1003 மீனா")

    def test_file_names(self):
        self.assertEqual(shares.archive_file("photo", 2, "image/jpeg"), "photo-2.jpg")
        self.assertEqual(shares.archive_file("horoscope", 1, "image/png"), "jathagam-1.png")
        self.assertEqual(shares.archive_file("horoscope", 1, "image/webp"), "jathagam-1.webp")
        self.assertEqual(shares.archive_file("photo", 1, "application/x-unknown"), "photo-1.bin")


class CustomerViewTests(unittest.TestCase):
    CONTACT_AND_ADDRESS_FIELDS = {"phone", "whatsapp", "email", "contact_name", "contact_relation", "birth_place",
                                  "birth_time", "birth_latitude", "birth_longitude", "birth_timezone", "city", "native_place",
                                  "work_location", "about", "expectations", "admin_notes", "assets", "siblings",
                                  "date_of_birth", "fee_paid", "registration_fee", "medical_notes", "medical_lab",
                                  "documents"}

    def test_customer_model_has_no_contact_or_address_fields(self):
        self.assertFalse(self.CONTACT_AND_ADDRESS_FIELDS & set(SharedProfile.model_fields))

    def test_customer_model_keeps_photos_ref_and_medical_summary(self):
        expected = {"photos", "share_ref", "district", "state", "blood_group", "medical_tested_on", "medical_results"}
        self.assertTrue(expected <= set(SharedProfile.model_fields))


class RequestLimitTests(unittest.TestCase):
    def test_share_defaults_to_thirty_days_and_unlimited_views(self):
        payload = ShareCreate(profile_ids=[uuid4()])
        self.assertEqual(payload.days, 30)
        self.assertIsNone(payload.view_limit)

    def test_share_rejects_empty_or_oversized_shortlists(self):
        with self.assertRaises(ValidationError):
            ShareCreate(profile_ids=[])
        with self.assertRaises(ValidationError):
            ShortlistIds(profile_ids=[uuid4() for _ in range(21)])

    def test_share_rejects_out_of_range_days(self):
        with self.assertRaises(ValidationError):
            ShareCreate(profile_ids=[uuid4()], days=0)
        with self.assertRaises(ValidationError):
            ShareCreate(profile_ids=[uuid4()], days=91)


if __name__ == "__main__":
    unittest.main()
