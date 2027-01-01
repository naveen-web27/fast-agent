"""WhatsApp sign-in on RightConnect's own server (standard library only): access tokens, code hashing, send limits,
number rules, the Meta message, rate limits and the wiring that keeps Supabase Auth out of it."""
import importlib.util
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


otp = load("whatsapp_otp", "app/features/auth/whatsapp_otp.py")
tokens = load("server_tokens", "app/features/auth/server_tokens.py")

SECRET = "s" * 40
OTHER = "o" * 40
NOW = 1_800_000_000
USER, SESSION = "c0000000-0000-4000-8000-000000000001", "d0000000-0000-4000-8000-000000000001"


class AccessTokenTests(unittest.TestCase):
    def test_round_trip_carries_user_session_and_mobile(self):
        token, expires = tokens.issue_access_token(SECRET, USER, SESSION, "9876543210", NOW)
        self.assertEqual(expires, NOW + tokens.ACCESS_SECONDS)
        self.assertTrue(tokens.is_ours(token))
        claims = tokens.verify_access_token(SECRET, token, NOW + 10)
        self.assertEqual((claims.auth_user_id, claims.session_id, claims.mobile), (USER, SESSION, "9876543210"))

    def test_expired_tampered_or_foreign_tokens_are_refused(self):
        token, _ = tokens.issue_access_token(SECRET, USER, SESSION, "9876543210", NOW)
        with self.assertRaises(tokens.TokenError):
            tokens.verify_access_token(SECRET, token, NOW + tokens.ACCESS_SECONDS)
        with self.assertRaises(tokens.TokenError):
            tokens.verify_access_token(OTHER, token, NOW)
        header, body, signature = token.split(".")
        claims = json.loads(tokens._unb64(body))
        claims["sub"] = "c0000000-0000-4000-8000-00000000beef"
        forged = f"{header}.{tokens._b64(json.dumps(claims).encode())}.{signature}"
        with self.assertRaises(tokens.TokenError):
            tokens.verify_access_token(SECRET, forged, NOW)
        none_alg = tokens._b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
        with self.assertRaises(tokens.TokenError):
            tokens.verify_access_token(SECRET, f"{none_alg}.{body}.", NOW)
        for junk in ["", "a.b", "a.b.c", "....", "x" * 50]:
            with self.subTest(token=junk), self.assertRaises(tokens.TokenError):
                tokens.verify_access_token(SECRET, junk, NOW)

    def test_supabase_tokens_are_routed_to_supabase(self):
        supabase_like = ".".join([tokens._b64(b'{"alg":"HS256"}'),
                                  tokens._b64(json.dumps({"iss": "https://x.supabase.co/auth/v1", "sub": USER}).encode()), "sig"])
        self.assertFalse(tokens.is_ours(supabase_like))
        self.assertFalse(tokens.is_ours("not-a-jwt"))

    def test_secret_rotation_and_weak_secrets(self):
        old, _ = tokens.issue_access_token(OTHER, USER, SESSION, None, NOW)
        self.assertEqual(tokens.verify_access_token(f"{SECRET}|{OTHER}", old, NOW).auth_user_id, USER)
        new, _ = tokens.issue_access_token(f"{SECRET}|{OTHER}", USER, SESSION, None, NOW)
        self.assertEqual(tokens.verify_access_token(SECRET, new, NOW).auth_user_id, USER)
        for weak in ["", "short", "x" * 31]:
            with self.subTest(secret=weak), self.assertRaises(tokens.TokenError):
                tokens.issue_access_token(weak, USER, SESSION, None, NOW)


class CodeTests(unittest.TestCase):
    def test_codes_are_six_random_digits(self):
        codes = {tokens.new_code() for _ in range(200)}
        self.assertTrue(all(len(code) == 6 and code.isdigit() for code in codes))
        self.assertGreater(len(codes), 150)

    def test_hash_is_bound_to_the_code_row_mobile_and_secret(self):
        stored = tokens.code_hash(SECRET, "row-1", "9876543210", "123456")
        self.assertEqual(len(stored), 64)
        self.assertTrue(tokens.code_matches(SECRET, "row-1", "9876543210", "123456", stored))
        self.assertTrue(tokens.code_matches(f"{OTHER}|{SECRET}", "row-1", "9876543210", "123456", stored))
        for args in [("row-2", "9876543210", "123456"), ("row-1", "9876543211", "123456"), ("row-1", "9876543210", "123457")]:
            with self.subTest(args=args):
                self.assertFalse(tokens.code_matches(SECRET, *args, stored))
        self.assertFalse(tokens.code_matches(OTHER, "row-1", "9876543210", "123456", stored))

    def test_refresh_tokens_are_random_and_only_hashes_are_kept(self):
        first, second = tokens.new_refresh_token(), tokens.new_refresh_token()
        self.assertNotEqual(first, second)
        self.assertGreaterEqual(len(first), 40)
        self.assertEqual(len(tokens.token_hash(first)), 64)
        self.assertNotIn(first, tokens.token_hash(first))


class SendLimitTests(unittest.TestCase):
    now = datetime(2027, 1, 14, 10, 0, tzinfo=timezone.utc)

    def test_one_code_per_resend_window(self):
        tokens.check_send_limits([], self.now)
        with self.assertRaises(tokens.CodeLimitError) as caught:
            tokens.check_send_limits([self.now - timedelta(seconds=10)], self.now)
        self.assertEqual(caught.exception.wait, tokens.RESEND_SECONDS - 10)
        tokens.check_send_limits([self.now - timedelta(seconds=tokens.RESEND_SECONDS)], self.now)

    def test_hourly_and_daily_caps(self):
        hour = [self.now - timedelta(minutes=5 + 10 * i) for i in range(tokens.HOURLY_CODES)]
        with self.assertRaises(tokens.CodeLimitError) as caught:
            tokens.check_send_limits(hour, self.now)
        self.assertGreater(caught.exception.wait, 0)
        day = [self.now - timedelta(hours=2 + i) for i in range(tokens.DAILY_CODES)]
        with self.assertRaises(tokens.CodeLimitError):
            tokens.check_send_limits(day, self.now)
        tokens.check_send_limits([self.now - timedelta(hours=25 + i) for i in range(20)], self.now)

    def test_placeholder_email_is_unique_per_number(self):
        self.assertEqual(tokens.placeholder_email("9876543210"), "wa919876543210@phone.rightconnect.app")


class NumberAndMessageTests(unittest.TestCase):
    def test_only_indian_mobiles(self):
        self.assertEqual(otp.indian_mobile("+91 98765 43210"), "9876543210")
        self.assertEqual(otp.indian_mobile("919876543210"), "9876543210")
        self.assertEqual(otp.whatsapp_to("9876543210"), "919876543210")
        for other in ["14155550123", "914142234567", "+44 7700 900123", "", None, "98765"]:
            with self.subTest(phone=other):
                self.assertIsNone(otp.whatsapp_to(other))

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


class WiringTests(unittest.TestCase):
    def test_code_endpoints_are_rate_limited_by_ip(self):
        sys.path.insert(0, str(ROOT))
        from app.core.protection import rules_for
        names = lambda method, path: {rule.name for rule in rules_for(method, path)}  # noqa: E731
        self.assertTrue({"wa-code-ip", "wa-code-ip-hour"} <= names("POST", "/auth/whatsapp/code"))
        self.assertIn("wa-verify-ip", names("POST", "/auth/whatsapp/verify"))
        self.assertIn("session-ip", names("POST", "/auth/session/refresh"))
        self.assertNotEqual(rules_for("POST", "/auth/hooks/send-sms"), (), "the old Supabase hook is gone, not exempt")

    def test_sign_in_no_longer_depends_on_supabase_auth(self):
        login = (ROOT / "app/features/auth/login_service.py").read_text()
        router = (ROOT / "app/features/auth/router.py").read_text()
        self.assertNotIn("supabase", login.lower())
        self.assertNotIn("send-sms", router)
        config = (ROOT / "app/core/config.py").read_text()
        self.assertNotIn("supabase_sms_hook_secret", config)
        self.assertIn("auth_token_secret", config)

    def test_codes_and_tokens_are_never_stored_in_plain_text(self):
        login = (ROOT / "app/features/auth/login_service.py").read_text()
        self.assertIn("code_hash=tokens.code_hash(", login)
        self.assertIn("refresh_hash=tokens.token_hash(refresh)", login)
        models = (ROOT / "app/models/auth_login.py").read_text()
        self.assertNotRegex(models, r"\b(code|refresh_token|access_token): Mapped")

    def test_whatsapp_accounts_cannot_onboard_with_a_typed_email(self):
        router = (ROOT / "app/features/auth/router.py").read_text()
        onboarding = router.split("async def complete_onboarding(", 1)[1].split("\n\n\n", 1)[0]
        self.assertIn('identity.source == "server"', onboarding)
        self.assertIn("placeholder_email(identity.mobile)", onboarding)

    def test_whatsapp_tokens_are_never_sent_to_supabase(self):
        offers_router = (ROOT / "app/features/offers/router.py").read_text()
        claim = offers_router.split("async def verified_email(", 1)[1].split("\n\n\n", 1)[0]
        self.assertLess(claim.index("server_tokens.is_ours(token)"), claim.index("httpx.AsyncClient"))
        deps = (ROOT / "app/security/dependencies.py").read_text()
        route = deps.split("async def get_auth_identity(", 1)[1]
        self.assertLess(route.index("server_tokens.is_ours(token)"), route.index("_supabase_user_id("))

    def test_common_setting_mixups_are_named_in_the_logs(self):
        source = (ROOT / "app/features/auth/whatsapp.py").read_text()
        for phrase in ["template.isdigit()", "WHATSAPP_OTP_LANGUAGE must be", "WHATSAPP_PHONE_NUMBER_ID must be", "132001"]:
            self.assertIn(phrase, source)

    def test_migration_schema_and_models_agree(self):
        import re
        migration = (ROOT.parent / "db/migrations/052_server_auth.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        models = (ROOT / "app/models/auth_login.py").read_text()
        tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", migration)
        self.assertEqual(tables, ["auth_logins", "auth_codes", "auth_sessions"])
        for table in tables:
            with self.subTest(table=table):
                self.assertIn(f"CREATE TABLE {table} (", schema)
                self.assertIn(f'__tablename__ = "{table}"', models)
                self.assertRegex(schema, rf"REVOKE ALL ON [^;]*\b{table}\b[^;]*FROM anon, authenticated;")
                block = migration.split(f"CREATE TABLE IF NOT EXISTS {table} (", 1)[1].split("\n);", 1)[0]
                for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
                    self.assertRegex(models, rf"\b{column}: Mapped", f"{table}.{column} missing in the ORM")


if __name__ == "__main__":
    unittest.main()
