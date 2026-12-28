"""WhatsApp sign-in: Supabase Send SMS hook signatures, number rules and the Meta message (standard library only)."""
import base64
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("whatsapp_otp", ROOT / "app/features/auth/whatsapp_otp.py")
otp = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = otp
SPEC.loader.exec_module(otp)

KEY = b"0123456789abcdef0123456789abcdef"
SECRET = "v1,whsec_" + base64.b64encode(KEY).decode()
NOW = 1_800_000_000
BODY = json.dumps({"user": {"phone": "919876543210"}, "sms": {"otp": "123456", "phone": "919876543210"}}).encode()


def headers(body=BODY, key=KEY, timestamp=NOW, msg_id="msg_1"):
    return {"webhook-id": msg_id, "webhook-timestamp": str(timestamp),
            "webhook-signature": otp.sign_hook(key, msg_id, str(timestamp), body)}


class HookSignatureTests(unittest.TestCase):
    def test_accepts_a_signed_recent_hook(self):
        otp.verify_hook(SECRET, headers(), BODY, NOW + 30)

    def test_accepts_any_of_several_signatures_and_rotated_secrets(self):
        other = base64.b64encode(b"x" * 32).decode()
        signed = headers()
        signed["webhook-signature"] = "v1,AAAA " + signed["webhook-signature"]
        otp.verify_hook(f"v1,whsec_{other}|{SECRET}", signed, BODY, NOW)

    def test_rejects_wrong_key_changed_body_old_or_missing_headers(self):
        cases = {
            "wrong key": (headers(key=b"y" * 32), BODY, NOW),
            "changed body": (headers(), BODY.replace(b"123456", b"999999"), NOW),
            "too old": (headers(), BODY, NOW + otp.SIGNATURE_TOLERANCE_SECONDS + 1),
            "future": (headers(), BODY, NOW - otp.SIGNATURE_TOLERANCE_SECONDS - 1),
            "missing": ({"webhook-id": "msg_1"}, BODY, NOW),
            "bad timestamp": ({**headers(), "webhook-timestamp": "soon"}, BODY, NOW),
        }
        for name, (sent, body, now) in cases.items():
            with self.subTest(name), self.assertRaises(otp.HookSignatureError):
                otp.verify_hook(SECRET, sent, body, now)

    def test_unset_or_broken_secret_rejects_everything(self):
        for secret in ["", "v1,whsec_not*base64"]:
            with self.subTest(secret=secret), self.assertRaises(otp.HookSignatureError):
                otp.verify_hook(secret, headers(), BODY, NOW)


class TargetAndNumberTests(unittest.TestCase):
    def test_code_goes_to_sms_phone_then_new_phone_then_phone(self):
        self.assertEqual(otp.hook_target(json.loads(BODY)), ("919876543210", "123456"))
        change = {"user": {"phone": "", "new_phone": "919123456789"}, "sms": {"otp": "654321"}}
        self.assertEqual(otp.hook_target(change), ("919123456789", "654321"))
        self.assertEqual(otp.hook_target({"user": {"phone": "919876543210"}, "sms": {}}), ("919876543210", None))

    def test_only_indian_mobiles(self):
        self.assertEqual(otp.indian_mobile("+91 98765 43210"), "9876543210")
        self.assertEqual(otp.indian_mobile("919876543210"), "9876543210")
        self.assertEqual(otp.whatsapp_to("9876543210"), "919876543210")
        for other in ["14155550123", "914142234567", "+44 7700 900123", "", None, "98765"]:
            with self.subTest(phone=other):
                self.assertIsNone(otp.whatsapp_to(other))


class MessageTests(unittest.TestCase):
    def test_copy_code_template_carries_the_code_twice(self):
        body = otp.otp_message("919876543210", "123456", "rightoffers_login", "en")
        self.assertEqual(body["to"], "919876543210")
        self.assertEqual(body["template"]["name"], "rightoffers_login")
        body_part, button = body["template"]["components"]
        self.assertEqual(body_part["parameters"][0]["text"], "123456")
        self.assertEqual((button["sub_type"], button["index"], button["parameters"][0]["text"]), ("url", "0", "123456"))

    def test_rejects_codes_that_are_not_plain(self):
        for code in ["", "12", "1234567890123456", "12 34", "<b>"]:
            with self.subTest(code=code), self.assertRaises(ValueError):
                otp.otp_message("919876543210", code, "t", "en")

    def test_hook_error_shape(self):
        self.assertEqual(otp.hook_error(429, "Wait"), {"error": {"http_code": 429, "message": "Wait"}})


class WiringTests(unittest.TestCase):
    def test_hook_is_not_rate_limited_by_ip(self):
        sys.path.insert(0, str(ROOT))
        from app.core.protection import rules_for
        self.assertEqual(rules_for("POST", "/auth/hooks/send-sms"), ())


if __name__ == "__main__":
    unittest.main()
