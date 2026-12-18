"""RightOffers app notification rules (standard library only): daily summary timing and text, Firebase topics,
service-account parsing, the FCM message shape, the signed-JWT format, and the migration/schema/ORM staying in step."""
import base64
import importlib.util
import json
import re
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("push_rules", ROOT / "app/features/notifications/rules.py")
rules = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = rules
SPEC.loader.exec_module(rules)

ACCOUNT = {"project_id": "rightoffers-app", "client_email": "fcm@rightoffers-app.iam.gserviceaccount.com",
           "private_key": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n", "private_key_id": "k1"}


def _b64url_json(part: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


class DigestTimingTests(unittest.TestCase):
    def test_sent_from_the_hour_for_three_hours_india_time(self):
        self.assertFalse(rules.digest_due(datetime(2026, 12, 18, 3, 29, tzinfo=timezone.utc), 9))  # 08:59 IST
        self.assertTrue(rules.digest_due(datetime(2026, 12, 18, 3, 30, tzinfo=timezone.utc), 9))   # 09:00 IST
        self.assertTrue(rules.digest_due(datetime(2026, 12, 18, 6, 29, tzinfo=timezone.utc), 9))   # 11:59 IST
        self.assertFalse(rules.digest_due(datetime(2026, 12, 18, 6, 30, tzinfo=timezone.utc), 9))  # 12:00 IST

    def test_india_date_rolls_over_at_india_midnight(self):
        self.assertEqual(rules.india_date(datetime(2026, 12, 18, 18, 29, tzinfo=timezone.utc)), date(2026, 12, 18))
        self.assertEqual(rules.india_date(datetime(2026, 12, 18, 18, 30, tzinfo=timezone.utc)), date(2026, 12, 19))


class MessageTests(unittest.TestCase):
    def test_summary_names_up_to_two_shops(self):
        self.assertEqual(rules.digest_message(1, ["Sri Bhavan"]), ("🔥 1 new offer near you today", "Sri Bhavan. Tap to see it."))
        self.assertEqual(rules.digest_message(2, ["Sri Bhavan", "Annapoorna"])[1], "Sri Bhavan and Annapoorna. Tap to see them.")
        self.assertEqual(rules.digest_message(5, ["Sri Bhavan", "sri  bhavan", "Annapoorna", "Kannan Stores"]),
                         ("🔥 5 new offers near you today", "Sri Bhavan, Annapoorna and 3 more. Tap to see them."))
        self.assertEqual(rules.digest_message(3, [])[1], "Tap to see today's offers from shops near you.")
        self.assertLessEqual(len(rules.digest_message(2, ["x" * 200, "y" * 200])[1]), rules.MAX_BODY)

    def test_topics_follow_the_postal_district(self):
        self.assertEqual(rules.area_topic("636001"), "area-636")
        for bad in ["", "036001", "63600", "6360011", "abcdef"]:
            with self.subTest(pin=bad), self.assertRaises(rules.RuleError):
                rules.area_topic(bad)

    def test_admin_text_is_trimmed_and_limited(self):
        self.assertEqual(rules.clean_text("  Pongal   offers\nnear you ", 65, "Title"), "Pongal offers near you")
        with self.assertRaises(rules.RuleError):
            rules.clean_text("   ", 65, "Title")
        with self.assertRaises(rules.RuleError):
            rules.clean_text("x" * 66, 65, "Title")

    def test_fcm_message_is_data_only_high_priority(self):
        message = rules.fcm_message("area-636", "T", "B", "https://rightoffers.in/", 3600, "daily-offers")["message"]
        self.assertEqual(message["topic"], "area-636")
        self.assertNotIn("notification", message)
        self.assertEqual(message["data"], {"title": "T", "body": "B", "url": "https://rightoffers.in/"})
        self.assertEqual(message["android"], {"priority": "high", "ttl": "3600s", "collapse_key": "daily-offers"})


class ServiceAccountTests(unittest.TestCase):
    def test_reads_json_or_base64(self):
        raw = json.dumps(ACCOUNT)
        self.assertIsNone(rules.load_service_account(""))
        self.assertEqual(rules.load_service_account(raw)["project_id"], "rightoffers-app")
        self.assertEqual(rules.load_service_account(base64.b64encode(raw.encode()).decode())["token_uri"],
                         "https://oauth2.googleapis.com/token")

    def test_rejects_unusable_keys(self):
        for raw in ["not json", "{bad", json.dumps({"project_id": "x"})]:
            with self.subTest(raw=raw), self.assertRaises(rules.RuleError):
                rules.load_service_account(raw)

    def test_jwt_asks_only_for_messaging_for_one_hour(self):
        info = rules.load_service_account(json.dumps(ACCOUNT))
        signing_input = rules.jwt_signing_input(info, datetime(2026, 12, 18, 3, 30, tzinfo=timezone.utc))
        header, claims = (_b64url_json(part) for part in signing_input.split("."))
        self.assertEqual(header, {"alg": "RS256", "typ": "JWT", "kid": "k1"})
        self.assertEqual(claims["iss"], ACCOUNT["client_email"])
        self.assertEqual(claims["scope"], "https://www.googleapis.com/auth/firebase.messaging")
        self.assertEqual(claims["aud"], "https://oauth2.googleapis.com/token")
        self.assertEqual(claims["exp"] - claims["iat"], 3600)
        self.assertRegex(rules.signed_jwt(signing_input, b"\xff\xfe"), r"^[\w-]+\.[\w-]+\.__4$")


class SchemaTests(unittest.TestCase):
    def test_migration_schema_and_model_list_the_same_columns(self):
        migration = (ROOT.parent / "db/migrations/046_push_digest_runs.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        model = (ROOT / "app/models/push.py").read_text()
        block = migration.split("CREATE TABLE IF NOT EXISTS push_digest_runs (", 1)[1].split("\n);", 1)[0]
        columns = re.findall(r"^\s{4}([a-z_]+) ", block, re.M)
        self.assertEqual(columns, ["run_date", "districts", "offers", "created_at"])
        self.assertIn("CREATE TABLE push_digest_runs (", schema)
        self.assertIn('__tablename__ = "push_digest_runs"', model)
        for column in columns:
            with self.subTest(column=column):
                self.assertRegex(model, rf"\b{column}: Mapped")


if __name__ == "__main__":
    unittest.main()
