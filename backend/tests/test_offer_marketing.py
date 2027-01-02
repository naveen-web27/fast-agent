"""Weekly offer messages on WhatsApp (standard library only): message text and Meta template body, frequency rule,
setup checks, STOP handling, admin-only routes and migration/ORM agreement."""
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from app.features.offers import bot, marketing  # noqa: E402  (standard library + rules.py only)

NOW = datetime(2027, 1, 15, 5, 0, tzinfo=timezone.utc)


class MessageTests(unittest.TestCase):
    def test_template_body_fills_the_three_variables_safely(self):
        body = marketing.template_message("919876543210", "rightoffers_weekly", "en_US", "Idappadi", 7,
                                          "25% OFF · Plum cake\tat   Anbu\n Bakery")
        self.assertEqual(body["type"], "template")
        self.assertEqual(body["template"]["name"], "rightoffers_weekly")
        self.assertEqual(body["template"]["language"], {"code": "en_US"})
        params = [p["text"] for p in body["template"]["components"][0]["parameters"]]
        self.assertEqual(params, ["Idappadi", "7", "25% OFF · Plum cake at Anbu Bakery"])
        self.assertFalse(any("\n" in p or "\t" in p or "    " in p for p in params))

    def test_long_offer_titles_are_shortened(self):
        top = marketing.highlight("X" * 100, "50% OFF", "Big Shop")
        self.assertLessEqual(len(top), marketing.PARAM_MAX)
        self.assertTrue(top.endswith("…"))
        self.assertEqual(marketing.highlight("Biryani", None, "Star"), "Biryani at Star")

    def test_preview_matches_the_template_and_mentions_stop(self):
        text = marketing.preview_text("Idappadi", 7, "Biryani at Star")
        self.assertIn("7 new offers near Idappadi", text)
        self.assertIn("Reply STOP", text)


class RuleTests(unittest.TestCase):
    def test_at_most_one_message_every_min_days(self):
        self.assertTrue(marketing.due(None, NOW))
        self.assertTrue(marketing.due(NOW - timedelta(days=marketing.MIN_DAYS), NOW))
        self.assertFalse(marketing.due(NOW - timedelta(days=marketing.MIN_DAYS - 1), NOW))

    def test_sending_stays_off_until_a_template_is_set(self):
        self.assertIn("business verification", marketing.setup_problem("", "en_US", "token", "1553387297856153"))
        self.assertIn("template's name", marketing.setup_problem("4258967027733747x-", "en_US", "t", "1553387297856153"))
        self.assertIn("language", marketing.setup_problem("rightoffers_weekly", "en-US", "t", "1553387297856153"))
        self.assertIn("WHATSAPP_TOKEN", marketing.setup_problem("rightoffers_weekly", "en_US", "", "1553387297856153"))
        self.assertIsNone(marketing.setup_problem("rightoffers_weekly", "en_US", "t", "1553387297856153"))

    def test_stop_buttons_and_words_opt_out(self):
        for text in ["STOP", "Stop promotions", "unsubscribe", "stop messages"]:
            with self.subTest(text=text):
                self.assertEqual(bot.parse(text).kind, "optout")


class WiringTests(unittest.TestCase):
    def test_routes_are_admin_only_and_registered(self):
        source = (ROOT / "app/features/offers/marketing_router.py").read_text()
        self.assertEqual(source.count("Depends(require_platform_admin)"), 2)
        registry = (ROOT / "app/features/router.py").read_text()
        self.assertLess(registry.index('prefix="/admin/offers/marketing"'), registry.index('prefix="/admin/offers"'))

    def test_only_opted_in_due_numbers_in_areas_with_new_offers_are_sent_to(self):
        service = (ROOT / "app/features/offers/marketing_service.py").read_text()
        start = service.split("async def start(", 1)[1].split("\n\n\n", 1)[0]
        for phrase in ["_opted()", "_due(now)", "areas[key].new_offers", "setup_problem("]:
            self.assertIn(phrase, start)
        self.assertIn("code == STOPPED_MARKETING", service)

    def test_each_number_is_claimed_before_sending_and_sends_do_not_overlap(self):
        service = (ROOT / "app/features/offers/marketing_service.py").read_text()
        claim = service.split("async def _claim(", 1)[1].split("\n\n\n", 1)[0]
        for phrase in ["_opted()", "_due(now)", ".returning("]:
            self.assertIn(phrase, claim)
        send = service.split("async def send(", 1)[1]
        self.assertLess(send.index("await _claim("), send.index("await whatsapp.send_message("))
        start = service.split("async def start(", 1)[1].split("\n\n\n", 1)[0]
        self.assertLess(start.index("pg_advisory_xact_lock"), start.index("MarketingCampaign.status == \"sending\""))

    def test_migration_schema_and_models_agree(self):
        migration = (ROOT.parent / "db/migrations/055_whatsapp_marketing.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        models = (ROOT / "app/models/whatsapp_bot.py").read_text()
        self.assertRegex(schema, r"\n\s+last_marketing_at TIMESTAMPTZ")
        self.assertIn("last_marketing_at: Mapped", models)
        block = migration.split("CREATE TABLE IF NOT EXISTS marketing_campaigns (", 1)[1].split("\n);", 1)[0]
        self.assertIn("CREATE TABLE marketing_campaigns (", schema)
        self.assertRegex(schema, r"REVOKE ALL ON [^;]*\bmarketing_campaigns\b[^;]*FROM anon, authenticated;")
        for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
            self.assertRegex(models, rf"\b{column}: Mapped")


if __name__ == "__main__":
    unittest.main()
