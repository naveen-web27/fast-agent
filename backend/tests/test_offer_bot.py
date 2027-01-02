"""RightOffers chatbot rules (standard library only): reading messages, Meta's webhook signature and payloads, reply
formats within WhatsApp's limits, and the wiring (rate limits, migration/ORM)."""
import hashlib
import hmac
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from app.features.offers import bot  # noqa: E402  (standard library + rules.py only)


def webhook(messages, phone_id="1553387297856153", field="messages"):
    return {"object": "whatsapp_business_account", "entry": [{"id": "4258967027733747", "changes": [
        {"field": field, "value": {"messaging_product": "whatsapp", "metadata": {"phone_number_id": phone_id},
                                   "messages": messages}}]}]}


class ParseTests(unittest.TestCase):
    def test_greetings_and_empty_messages_show_help(self):
        for text in ["Hi", "hello!", "menu", "வணக்கம்", "", None, "thanks"]:
            with self.subTest(text=text):
                self.assertEqual(bot.parse(text).kind, "help")

    def test_area_product_and_deal_words(self):
        self.assertEqual(bot.parse("offers near 636101"), bot.Intent("offers", pincode="636101"))
        self.assertEqual(bot.parse("biryani in 636101"), bot.Intent("offers", pincode="636101", words="biryani"))
        self.assertEqual(bot.parse("buy 1 get 1"), bot.Intent("offers", deal="bogo"))
        self.assertEqual(bot.parse("50% off saree"), bot.Intent("offers", words="saree", min_pct=50))
        self.assertEqual(bot.parse("combo near 636008"), bot.Intent("offers", pincode="636008", deal="combo"))
        self.assertEqual(bot.parse("best deals in salem"), bot.Intent("offers", words="salem"))

    def test_shop_stats_consent_and_buttons(self):
        self.assertEqual(bot.parse("menu Anbu Bakery"), bot.Intent("shop", shop="anbu bakery"))
        self.assertEqual(bot.parse("My stats").kind, "stats")
        self.assertEqual(bot.parse("Send me offers").kind, "optin")
        self.assertEqual(bot.parse("STOP").kind, "optout")
        self.assertEqual(bot.parse("deals"), bot.Intent("offers", min_pct=25))
        self.assertEqual(bot.parse("optin").kind, "optin")


class WebhookTests(unittest.TestCase):
    def test_signature_is_checked_against_the_raw_body(self):
        body = json.dumps(webhook([])).encode()
        good = "sha256=" + hmac.new(b"app-secret", body, hashlib.sha256).hexdigest()
        self.assertTrue(bot.signature_ok("app-secret", body, good))
        self.assertFalse(bot.signature_ok("app-secret", body + b" ", good))
        self.assertFalse(bot.signature_ok("other", body, good))
        self.assertFalse(bot.signature_ok("", body, good))
        self.assertFalse(bot.signature_ok("app-secret", body, None))

    def test_reads_texts_and_button_replies_from_indian_numbers_only(self):
        payload = webhook([
            {"from": "919876543210", "id": "wamid.1", "type": "text", "text": {"body": "biryani"}},
            {"from": "919876543210", "id": "wamid.2", "type": "interactive", "interactive": {"button_reply": {"id": "deals", "title": "x"}}},
            {"from": "14155550123", "id": "wamid.3", "type": "text", "text": {"body": "hi"}},
            {"from": "919876543210", "id": "wamid.4", "type": "image", "image": {}},
        ])
        self.assertEqual(bot.inbound_messages(payload, "1553387297856153"), [
            {"id": "wamid.1", "mobile": "9876543210", "text": "biryani", "kind": "text"},
            {"id": "wamid.2", "mobile": "9876543210", "text": "deals", "kind": "interactive"},
            {"id": "wamid.4", "mobile": "9876543210", "text": "", "kind": "image"}])

    def test_the_number_ids_in_a_payload_are_reported(self):
        self.assertEqual(bot.phone_ids(webhook([], phone_id="999")), {"999"})
        self.assertEqual(bot.phone_ids({}), set())

    def test_other_numbers_and_status_updates_are_ignored(self):
        message = [{"from": "919876543210", "id": "wamid.1", "type": "text", "text": {"body": "hi"}}]
        self.assertEqual(bot.inbound_messages(webhook(message, phone_id="999"), "1553387297856153"), [])
        self.assertEqual(bot.inbound_messages(webhook(message, field="account_update"), "1553387297856153"), [])
        self.assertEqual(bot.inbound_messages({"entry": [{"changes": [{"field": "messages", "value": {
            "metadata": {"phone_number_id": "1553387297856153"}, "statuses": [{"id": "x"}]}}]}]}, "1553387297856153"), [])


class ReplyTests(unittest.TestCase):
    def test_whatsapp_buttons_stay_within_meta_limits(self):
        reply = bot.help_reply("Idappadi (636101)")
        [body] = bot.whatsapp_messages("919876543210", reply)
        buttons = body["interactive"]["action"]["buttons"]
        self.assertLessEqual(len(buttons), 3)
        self.assertTrue(all(len(button["reply"]["title"]) <= 20 for button in buttons))
        self.assertLessEqual(len(body["interactive"]["body"]["text"]), 1024)
        self.assertIn("63825 95243", body["interactive"]["body"]["text"])

    def test_long_replies_go_as_text_then_buttons(self):
        offers = [{"title": "X" * 180, "shop": "Shop", "area": "Area", "deal": "Buy 1 Get 1", "deal_auto": True, "ends": "12 Jan",
                   "url": "https://rightoffers.in/o/abc"} for _ in range(5)]
        bodies = bot.whatsapp_messages("919876543210", bot.offers_reply(offers, "Idappadi (636101)", "biryani"))
        self.assertEqual([body["type"] for body in bodies], ["text", "interactive"])
        self.assertIn("(auto) = deal type guessed", bodies[0]["text"]["body"])

    def test_reply_headings_read_naturally(self):
        offer = [{"title": "x", "shop": "s", "area": "a", "deal": "", "ends": "3 Jan", "url": "u"}]
        self.assertTrue(bot.offers_reply(offer, "Idappadi (637101)", None).text.startswith("🔥 *Top offers near Idappadi"))
        self.assertTrue(bot.offers_reply(offer, "Idappadi (637101)", "biryani").text.startswith("🔥 *Top offers for biryani near"))

    def test_pasted_settings_lose_stray_spaces_and_line_breaks(self):
        config = (ROOT / "app/core/config.py").read_text()
        self.assertIn('@field_validator("app_base_url"', config)
        self.assertIn("value.strip()", config)

    def test_empty_results_and_owner_stats_explain_what_to_do(self):
        self.assertIn("PIN code", bot.offers_reply([], None, "biryani").text)
        self.assertIn("shop's phone", bot.stats_reply([]).text)
        self.assertIn("STOP", bot.optin_reply("Idappadi (636101)").text)


class WiringTests(unittest.TestCase):
    def test_webhook_is_exempt_and_the_web_chat_is_limited(self):
        from app.core.protection import rules_for
        self.assertEqual(rules_for("POST", "/whatsapp/webhook"), ())
        self.assertIn("offer-bot", {rule.name for rule in rules_for("POST", "/offers/bot")})

    def test_webhook_checks_the_signature_before_reading_messages(self):
        source = (ROOT / "app/features/offers/bot_router.py").read_text()
        receive = source.split("async def receive_webhook(", 1)[1]
        self.assertLess(receive.index("bot.signature_ok("), receive.index("json.loads(body)"))
        self.assertIn("first_time(session, message[\"id\"])", source)

    def test_first_messages_create_the_contact_before_locking_it(self):
        service = (ROOT / "app/features/offers/bot_service.py").read_text()
        answer = service.split("async def answer(", 1)[1].split("\n\n\n", 1)[0]
        self.assertLess(answer.index("on_conflict_do_nothing("), answer.index("with_for_update=True"))

    def test_migration_schema_and_models_agree(self):
        migration = (ROOT.parent / "db/migrations/054_whatsapp_bot.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        models = (ROOT / "app/models/whatsapp_bot.py").read_text()
        for table in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", migration):
            with self.subTest(table=table):
                self.assertIn(f"CREATE TABLE {table} (", schema)
                self.assertIn(f'__tablename__ = "{table}"', models)
                self.assertRegex(schema, rf"REVOKE ALL ON [^;]*\b{table}\b[^;]*FROM anon, authenticated;")
                block = migration.split(f"CREATE TABLE IF NOT EXISTS {table} (", 1)[1].split("\n);", 1)[0]
                for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
                    self.assertRegex(models, rf"\b{column}: Mapped")


if __name__ == "__main__":
    unittest.main()
