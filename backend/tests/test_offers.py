"""Namma Ooru Offers rules (standard library only): abuse filter, phone/link/coupon checks, images, offer dates, poster slots,
trending weights, boosts, vote counting, rate limits and the migration/schema/ORM staying in step."""
import base64
import importlib.util
import re
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("offer_rules", ROOT / "app/features/offers/rules.py")
rules = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = rules
SPEC.loader.exec_module(rules)

NOW = datetime(2026, 12, 14, 6, 0, tzinfo=timezone.utc)  # 11:30 India time
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"0" * 100


class AbuseFilterTests(unittest.TestCase):
    def test_blocks_english_tamil_and_tanglish_abuse(self):
        for text in ["F u c k this", "fuuuuck deal", "sh1t price", "Sexy saree sale", "xxx videos", "punda",
                     "புண்டை", "மோசம் ஓத்தா", "nude photos", "Th3vidiya"]:
            with self.subTest(text=text):
                self.assertIsNotNone(rules.blocked_word(text))

    def test_allows_ordinary_offer_text(self):
        for text in ["50% OFF on all shirts", "XXXL sizes available", "Unisex salon", "Sunni mosque road", "Essex blue",
                     "Shiitake mushroom biryani", "அருமையான பொங்கல் சலுகை", "Buy 1 get 1 free", "Mothers day special",
                     "Scunthorpe", "Dickson street", "Assorted sweets"]:
            with self.subTest(text=text):
                self.assertIsNone(rules.blocked_word(text))

    def test_extra_words_come_from_settings(self):
        self.assertEqual(rules.blocked_word("cheap fake brand", "fake brand, copy"), "fake brand")
        with self.assertRaises(rules.RuleError):
            rules.check_text("scam", "ok title", "total scam")


class FieldTests(unittest.TestCase):
    def test_phone_numbers_are_ten_digits(self):
        self.assertEqual(rules.phone_number("+91 98765 43210"), "9876543210")
        self.assertEqual(rules.phone_number("098765-43210"), "9876543210")
        self.assertEqual(rules.phone_number("4142 234567"), "4142234567")
        self.assertIsNone(rules.phone_number("", required=False))
        for bad in ["12345", "0123456789", "41422345678"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.phone_number(bad)
        with self.assertRaises(rules.RuleError):
            rules.phone_number("4142234567", mobile=True)

    def test_links_must_be_plain_https(self):
        self.assertEqual(rules.https_url("swiggy.com/menu/abc"), "https://swiggy.com/menu/abc")
        self.assertIsNone(rules.https_url("  "))
        for bad in ["http://shop.in", "https://user:pw@shop.in", "https://shop.in:8443/x", "javascript:alert(1)",
                    "https://shop.in/<script>", "https://localhost/x"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.https_url(bad)

    def test_map_links_must_be_google_maps(self):
        for good in ["https://maps.app.goo.gl/AbC123", "https://www.google.com/maps/place/Shop", "https://goo.gl/maps/xyz",
                     "https://maps.google.co.in/?q=1"]:
            with self.subTest(good=good):
                self.assertEqual(rules.https_url(good, maps=True), good)
        for bad in ["https://evil.example/maps", "https://www.google.com/search?q=x", "https://goo.gl/abc"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.https_url(bad, maps=True)

    def test_coupon_codes(self):
        self.assertEqual(rules.coupon(" pongal 50 "), "PONGAL50")
        self.assertIsNone(rules.coupon(""))
        for bad in ["A", "SAVE%20", "-START", "X" * 25]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.coupon(bad)


class ImageTests(unittest.TestCase):
    def test_real_type_comes_from_signature(self):
        for raw, kind in [(JPEG, "image/jpeg"), (PNG, "image/png"), (WEBP, "image/webp")]:
            data = "data:image/anything;base64," + base64.b64encode(raw).decode()
            self.assertEqual(rules.image_bytes(data, 1000), (raw, kind))

    def test_rejects_other_files_bad_base64_and_large_images(self):
        with self.assertRaisesRegex(rules.RuleError, "JPG, PNG or WebP"):
            rules.image_bytes(base64.b64encode(b"GIF89a" + b"0" * 20).decode(), 1000)
        with self.assertRaisesRegex(rules.RuleError, "could not be read"):
            rules.image_bytes("not base64!!", 1000)
        with self.assertRaisesRegex(rules.RuleError, "larger than"):
            rules.image_bytes(base64.b64encode(JPEG).decode(), 50)

    def test_menu_pdf(self):
        self.assertEqual(rules.pdf_bytes(b"%PDF-1.7 menu"), b"%PDF-1.7 menu")
        with self.assertRaises(rules.RuleError):
            rules.pdf_bytes(JPEG)
        with self.assertRaises(rules.RuleError):
            rules.pdf_bytes(b"%PDF-" + b"0" * rules.MAX_MENU_PDF_BYTES)


class OfferDateTests(unittest.TestCase):
    pack_end = NOW + timedelta(days=30)

    def test_default_is_fifteen_days_but_never_past_the_pack(self):
        self.assertEqual(rules.offer_window(NOW, self.pack_end, None, 15, 30), NOW + timedelta(days=15))
        short_pack = NOW + timedelta(days=4)
        self.assertEqual(rules.offer_window(NOW, short_pack, None, 15, 30), short_pack)

    def test_chosen_date_ends_at_midnight_india_time(self):
        end = rules.offer_window(NOW, self.pack_end, date(2026, 12, 20), 15, 30)
        self.assertEqual(end.astimezone(rules.IST).isoformat(), "2026-12-20T23:59:59+05:30")
        self.assertEqual(rules.offer_window(NOW, self.pack_end, date(2026, 12, 14), 15, 30).astimezone(rules.IST).date(),
                         date(2026, 12, 14))

    def test_last_allowed_day_is_clamped_and_later_days_are_refused(self):
        last_day = self.pack_end.astimezone(rules.IST).date()
        self.assertEqual(rules.offer_window(NOW, self.pack_end, last_day, 15, 30), self.pack_end)
        with self.assertRaisesRegex(rules.RuleError, "at most"):
            rules.offer_window(NOW, self.pack_end, last_day + timedelta(days=1), 15, 30)
        with self.assertRaisesRegex(rules.RuleError, "past"):
            rules.offer_window(NOW, self.pack_end, date(2026, 12, 13), 15, 30)

    def test_editing_counts_thirty_days_from_the_original_start(self):
        started = NOW - timedelta(days=20)
        with self.assertRaises(rules.RuleError):
            rules.offer_window(NOW, self.pack_end, date(2027, 1, 5), 15, 30, start=started)
        self.assertLessEqual(rules.offer_window(NOW, self.pack_end, date(2026, 12, 23), 15, 30, start=started),
                             started + timedelta(days=30))


class SlotAndRankingTests(unittest.TestCase):
    def test_pick_pack_uses_the_longest_running_pack_with_a_free_slot(self):
        packs = [
            rules.PackSlots("old", NOW + timedelta(days=5), 3, 1),
            rules.PackSlots("new", NOW + timedelta(days=28), 3, 2),
            rules.PackSlots("full", NOW + timedelta(days=29), 3, 3),
            rules.PackSlots("expired", NOW - timedelta(days=1), 3, 0),
        ]
        self.assertEqual(rules.pick_pack(packs, NOW).pack_id, "new")
        self.assertIsNone(rules.pick_pack(packs[2:], NOW))
        self.assertEqual(rules.PackSlots("x", NOW, 3, 5).free, 0)

    def test_trending_weight_fades_and_stops_after_three_days(self):
        self.assertEqual(rules.trend_weight(0), 1)
        self.assertAlmostEqual(rules.trend_weight(24), 0.5)
        self.assertGreater(rules.trend_weight(48), rules.trend_weight(72))
        self.assertEqual(rules.trend_weight(73), 0)
        self.assertEqual(rules.trend_weight(-1), 0)

    def test_boosts_stack(self):
        self.assertEqual(rules.boost_until(NOW, None, 3), NOW + timedelta(days=3))
        self.assertEqual(rules.boost_until(NOW, NOW + timedelta(days=1), 3), NOW + timedelta(days=4))
        self.assertEqual(rules.boost_until(NOW, NOW - timedelta(days=1), 3), NOW + timedelta(days=3))

    def test_vote_changes(self):
        self.assertEqual(rules.vote_change(None, 1), (1, 0))
        self.assertEqual(rules.vote_change(1, -1), (-1, 1))
        self.assertEqual(rules.vote_change(-1, 0), (0, -1))
        self.assertEqual(rules.vote_change(1, 1), (0, 0))

    def test_slugs_are_short_and_unambiguous(self):
        slug = rules.new_slug()
        self.assertRegex(slug, r"^[a-z2-9]{10}$")
        self.assertFalse(set(slug) & set("01lo"))


class DailyStatusTests(unittest.TestCase):
    @staticmethod
    def at(hour, minute=0, day=14):
        """A UTC instant for this India clock time on 2026-12-<day>."""
        return datetime(2026, 12, day, hour, minute, tzinfo=rules.IST).astimezone(timezone.utc)

    def test_hours_are_optional_but_must_be_a_same_day_range(self):
        from datetime import time
        self.assertEqual(rules.daily_hours(None, None), (None, None))
        self.assertEqual(rules.daily_hours(time(12, 0, 30), time(22, 0)), (time(12, 0), time(22, 0)))
        for bad in [(time(12), None), (None, time(22)), (time(22), time(12)), (time(12), time(12))]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.daily_hours(*bad)

    def test_all_day_offers_are_always_live(self):
        for hour in (0, 9, 23):
            self.assertEqual(rules.live_state(self.at(hour), None, None, None, None, None), ("live", None))

    def test_hours_decide_starts_live_and_closed(self):
        from datetime import time
        noon, ten = time(12), time(22)
        self.assertEqual(rules.live_state(self.at(9), noon, ten, None, None, None), ("starts_at", noon))
        self.assertEqual(rules.live_state(self.at(12), noon, ten, None, None, None), ("live", None))
        self.assertEqual(rules.live_state(self.at(21, 59), noon, ten, None, None, None), ("live", None))
        self.assertEqual(rules.live_state(self.at(22), noon, ten, None, None, None), ("closed", noon))

    def test_owner_status_counts_only_on_its_india_date(self):
        from datetime import time
        today, tomorrow = date(2026, 12, 14), self.at(13, day=15)
        self.assertEqual(rules.live_state(self.at(18), None, None, "out_of_stock", today, None)[0], "out_of_stock")
        self.assertEqual(rules.live_state(tomorrow, None, None, "out_of_stock", today, None), ("live", None))
        self.assertEqual(rules.live_state(self.at(18), None, None, "crowded", today, None), ("crowded", None))
        self.assertEqual(rules.live_state(self.at(18), None, None, "ending_soon", today, None), ("ending_soon", None))
        # 'Going live at 5 PM' waits until then, then follows the normal hours.
        self.assertEqual(rules.live_state(self.at(15), None, None, "starts_at", today, time(17)), ("starts_at", time(17)))
        self.assertEqual(rules.live_state(self.at(17, 1), None, None, "starts_at", today, time(17)), ("live", None))
        # Crowded after closing time still shows closed.
        self.assertEqual(rules.live_state(self.at(23), time(12), time(22), "crowded", today, None), ("closed", time(12)))
        # 00:30 India time is already the next India date even though it is still the 14th in UTC.
        self.assertEqual(rules.live_state(self.at(0, 30, day=15), None, None, "out_of_stock", today, None), ("live", None))

    def test_going_live_time(self):
        from datetime import time
        self.assertEqual(rules.start_time(self.at(15, 10), None, 120, None), time(17, 10))
        self.assertEqual(rules.start_time(self.at(15), time(17, 0, 45), None, time(22)), time(17))
        for at, minutes, close in [(time(14), None, None), (None, 3, None), (None, 13 * 60, None), (time(23), None, time(22)),
                                   (None, None, None)]:
            with self.subTest(at=at, minutes=minutes), self.assertRaises(rules.RuleError):
                rules.start_time(self.at(15), at, minutes, close)
        with self.assertRaisesRegex(rules.RuleError, "today"):
            rules.start_time(self.at(23), None, 120, None)


class AdminBannerTests(unittest.TestCase):
    def test_owner_email_is_cleaned_and_checked(self):
        self.assertEqual(rules.owner_email("  Murugan.Stores@Gmail.com "), "murugan.stores@gmail.com")
        self.assertIsNone(rules.owner_email("  "))
        for bad in ["murugan", "a@b", "two@@gmail.com", "x y@gmail.com"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.owner_email(bad)

    def test_rotation_is_fair_daily_and_stable(self):
        pool = list(range(30))
        today = rules.rotation(pool, "2026-12-15:636016", 5)
        self.assertEqual(today, rules.rotation(pool, "2026-12-15:636016", 5))
        self.assertTrue(set(today) <= set(range(rules.ROTATION_POOL)), "only the best candidates rotate")
        days = {tuple(rules.rotation(pool, f"2026-12-{day:02d}:636016", 5)) for day in range(1, 11)}
        self.assertGreater(len(days), 5, "the mix changes from day to day")
        self.assertEqual(rules.rotation(pool, "x", 0), [])

    def test_paid_banners_come_first_without_duplicates(self):
        mixed = rules.spotlight_mix(["paid-a", "paid-b", "paid-a"], ["paid-b", "x", "y", "z"], "seed", 4)
        self.assertEqual(mixed[:2], [("paid-a", True), ("paid-b", True)])
        self.assertEqual(len(mixed), 4)
        self.assertEqual(len({item for item, _ in mixed}), 4)
        self.assertTrue(all(not sponsored for _, sponsored in mixed[2:]))
        self.assertEqual(len(rules.spotlight_mix([f"p{i}" for i in range(9)], ["x"], "s", 5)), 5)


class FreeOfferTests(unittest.TestCase):
    def test_first_offers_are_free_one_at_a_time(self):
        self.assertEqual(rules.free_offer(0, False, 3), (3, None))
        self.assertEqual(rules.free_offer(2, False, 3), (1, None))
        self.assertEqual(rules.free_offer(1, True, 3), (2, "running"))
        self.assertEqual(rules.free_offer(3, False, 3), (0, "used"))
        self.assertEqual(rules.free_offer(5, True, 3), (0, "used"))
        self.assertEqual(rules.free_offer(0, False, 0), (0, "used"))


class TableQrTests(unittest.TestCase):
    def test_google_review_link_must_be_google(self):
        self.assertEqual(rules.google_review_url("g.page/r/CbXyz/review"), "https://g.page/r/CbXyz/review")
        self.assertEqual(rules.google_review_url("https://search.google.com/local/writereview?placeid=abc"),
                         "https://search.google.com/local/writereview?placeid=abc")
        self.assertIsNone(rules.google_review_url("  "))
        for bad in ["https://evil.example/review", "http://g.page/r/x", "https://g.page.evil.com/x"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.google_review_url(bad)

    def test_renewing_the_qr_plan_early_keeps_the_remaining_days(self):
        self.assertEqual(rules.qr_plan_start(NOW, None), NOW)
        self.assertEqual(rules.qr_plan_start(NOW, NOW + timedelta(days=12)), NOW + timedelta(days=12))
        self.assertEqual(rules.qr_plan_start(NOW, NOW - timedelta(days=1)), NOW)


class LuckyDrawTests(unittest.TestCase):
    def test_bill_numbers_are_compared_without_spaces_or_case(self):
        self.assertEqual(rules.bill_number(" inv- 0042 "), "INV-0042")
        self.assertEqual(rules.bill_number("12/345"), "12/345")
        for bad in ["", "   ", "-12", "bill#1", "x" * 25]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.bill_number(bad)

    def test_owner_sees_masked_mobiles_and_public_sees_bill_tail(self):
        self.assertEqual(rules.mask_mobile("9876543210"), "98•••••210")
        self.assertEqual(rules.bill_hint("INV-0042"), "••042")
        self.assertEqual(rules.bill_hint("12"), "12")

    def test_draw_end_is_the_end_of_an_india_day_within_the_limit(self):
        today = NOW.astimezone(rules.IST).date()
        self.assertEqual(rules.draw_window(NOW, today + timedelta(days=7)), rules.end_of_day(today + timedelta(days=7)))
        with self.assertRaises(rules.RuleError):
            rules.draw_window(NOW, today - timedelta(days=1))
        with self.assertRaises(rules.RuleError):
            rules.draw_window(NOW, today + timedelta(days=rules.MAX_DRAW_DAYS + 1))

    def test_winner_is_one_of_the_entries(self):
        self.assertIsNone(rules.pick_winner([]))
        self.assertEqual(rules.pick_winner(["a", "b", "c"], chooser=lambda items: items[-1]), "c")
        self.assertIn(rules.pick_winner(["a", "b", "c"]), {"a", "b", "c"})


class ExtendTests(unittest.TestCase):
    def test_extension_runs_a_new_period_from_today_within_the_new_pack(self):
        pack_end = NOW + timedelta(days=30)
        self.assertEqual(rules.extended_end(NOW, pack_end, 30), pack_end)
        self.assertEqual(rules.extended_end(NOW, NOW + timedelta(days=45), 30), NOW + timedelta(days=30))
        self.assertEqual(rules.extended_end(NOW, NOW + timedelta(days=10), 30), NOW + timedelta(days=10))


class LoyaltyTests(unittest.TestCase):
    DAY = timedelta(days=1)

    def test_owner_sets_up_to_three_rewards(self):
        self.assertEqual(rules.loyalty_tiers("spend", [(3000, " Big  gift "), (1000, "Dessert")]),
                         [{"need": 1000, "reward": "Dessert"}, {"need": 3000, "reward": "Big gift"}])
        self.assertEqual(rules.loyalty_tiers("visits", [(5, "Free coffee")]), [{"need": 5, "reward": "Free coffee"}])
        self.assertEqual(rules.loyalty_tiers(None, [(5, "x")]), [])
        bad = [("spend", []), ("spend", [(1000, "A1x")] * 4), ("spend", [(50, "Dessert")]), ("visits", [(1, "Coffee")]),
               ("spend", [(1000, "ok")]), ("spend", [(1000, "Dessert"), (1000, "Cake")]), ("points", [(5, "Coffee")])]
        for mode, tiers in bad:
            with self.subTest(mode=mode, tiers=tiers), self.assertRaises(rules.RuleError):
                rules.loyalty_tiers(mode, tiers)

    def test_balance_adds_bills_and_deducts_rewards(self):
        start = NOW - 30 * self.DAY
        entries = [(start, 1200), (start + self.DAY, 900), (start + 2 * self.DAY, -2000), (start + 3 * self.DAY, 450)]
        self.assertEqual(rules.loyalty_balance(entries, NOW), 550)

    def test_bills_older_than_six_months_stop_counting(self):
        self.assertEqual(rules.loyalty_balance([(NOW - 200 * self.DAY, 3000), (NOW - 10 * self.DAY, 500)], NOW), 500)
        self.assertEqual(rules.loyalty_balance([(NOW - 182 * self.DAY, 3000)], NOW), 3000)

    def test_a_reward_uses_the_oldest_bills_first(self):
        # 3000 seven months ago paid for a 2000 reward five months ago; the 1000 left has expired; 500 today counts.
        entries = [(NOW - 210 * self.DAY, 3000), (NOW - 150 * self.DAY, -2000), (NOW, 500)]
        self.assertEqual(rules.loyalty_balance(entries, NOW), 500)
        # Old bill + new bill, reward takes the old one first, so more of the new bill stays.
        entries = [(NOW - 170 * self.DAY, 1000), (NOW - 20 * self.DAY, 1500), (NOW - 10 * self.DAY, -1000)]
        self.assertEqual(rules.loyalty_balance(entries, NOW), 1500)

    def test_progress_shows_ready_rewards_and_the_next_goal(self):
        tiers = [{"need": 1000, "reward": "Dessert"}, {"need": 2000, "reward": "Gift"}, {"need": 3000, "reward": "Big gift"}]
        self.assertEqual(rules.loyalty_progress(2150, tiers), (tiers[:2], tiers[2], 850))
        self.assertEqual(rules.loyalty_progress(0, tiers), ([], tiers[0], 1000))
        self.assertEqual(rules.loyalty_progress(5000, tiers), (tiers, None, None))

    def test_monthly_totals_cover_six_india_months(self):
        now = datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)
        entries = [(datetime(2026, 11, 30, 19, 0, tzinfo=timezone.utc), 400),  # 1 Dec 00:30 India time
                   (datetime(2026, 12, 5, tzinfo=timezone.utc), 600), (datetime(2026, 12, 6, tzinfo=timezone.utc), -1000),
                   (datetime(2026, 1, 1, tzinfo=timezone.utc), 999)]
        self.assertEqual(rules.loyalty_months(entries, now),
                         [("2026-07", 0), ("2026-08", 0), ("2026-09", 0), ("2026-10", 0), ("2026-11", 0), ("2026-12", 1000)])

    def test_order_counts_are_a_shop_event(self):
        self.assertIn("order", rules.SHOP_EVENT_KINDS)


class OffersDomainTests(unittest.TestCase):
    def test_only_listed_domains_open_rightoffers(self):
        allowed = {"rightoffers.in", "www.rightoffers.in"}
        self.assertEqual(rules.offers_host("rightoffers.in", allowed), "rightoffers.in")
        self.assertEqual(rules.offers_host("RightOffers.in:443", allowed), "rightoffers.in")
        self.assertEqual(rules.offers_host("www.rightoffers.in.", allowed), "www.rightoffers.in")
        for other in ["rightconnect.app", "evil.rightoffers.in", "rightoffers.in.evil.com", "", None, "[::1]:8000"]:
            with self.subTest(host=other):
                self.assertIsNone(rules.offers_host(other, allowed))
        self.assertIsNone(rules.offers_host("rightoffers.in", set()))


class ProductTypeTests(unittest.TestCase):
    def test_tags_are_cleaned_deduplicated_and_limited(self):
        self.assertEqual(rules.offer_tags([" #Biryani ", "Mutton   Biryani", "biryani", "", "Grill & BBQ"]),
                         ["biryani", "mutton biryani", "grill & bbq"])
        self.assertEqual(rules.offer_tags(["பிரியாணி"]), ["பிரியாணி"])
        self.assertIsNone(rules.offer_tags(None))
        self.assertEqual(rules.offer_tags([]), [])
        for bad in [["a"], ["<script>"], ["x" * 25], ["_hidden"], ["50%"]]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.offer_tags(bad)
        with self.assertRaises(rules.RuleError):
            rules.offer_tags([f"type {n}" for n in range(rules.MAX_OFFER_TAGS + 1)])

    def test_feed_product_param_is_normalised_or_ignored(self):
        self.assertEqual(rules.tag("  Ice   Cream "), "ice cream")
        self.assertIsNone(rules.tag("%"))
        self.assertIsNone(rules.tag(""))

    def test_listed_types_have_words_and_short_words_match_whole(self):
        self.assertEqual(set(rules.PRODUCT_TYPES), set(rules.CATEGORIES))
        for category, types in rules.PRODUCT_TYPES.items():
            for key, words in types.items():
                with self.subTest(category=category, key=key):
                    self.assertEqual(rules.tag(key), key)
                    self.assertTrue(words)
                    for word in words:
                        self.assertRegex(word, r"^[a-z][a-z -]*[a-z]$")
        self.assertIn("briyani", rules.product_words("biryani"))
        self.assertEqual(rules.product_words("mutton biryani"), ())
        self.assertEqual(rules.word_regex("ac"), r"\mac\M")
        self.assertEqual(rules.word_regex("shirt"), r"\mshirt")
        self.assertEqual(rules.word_regex("ice cream"), r"\mice\ cream")
        # Same word boundaries in Python terms: the prefix rule keeps plurals, the whole-word rule blocks look-alikes.
        python = lambda word: re.compile(rules.word_regex(word).replace(r"\m", r"\b").replace(r"\M", r"\b"), re.I)  # noqa: E731
        self.assertTrue(python("shirt").search("T-Shirts 50% off"))
        self.assertFalse(python("ac").search("Mobile accessories sale"))
        self.assertTrue(python("ac").search("1.5 ton AC offer"))

    def test_frontend_lists_the_same_product_types(self):
        script = (ROOT.parent / "frontend/assets/offers.js").read_text()
        block = script.split("const PRODUCT_TYPES = {", 1)[1].split("\n  };", 1)[0]
        frontend = {name: re.findall(r"'([^']+)'", items) for name, items in re.findall(r"(\w+): \[([^\]]*)\]", block)}
        self.assertEqual(frontend, {category: list(types) for category, types in rules.PRODUCT_TYPES.items()})


class DealTypeTests(unittest.TestCase):
    def test_detects_common_deals_in_english_and_tamil(self):
        cases = {
            "Buy 1 Get 1 Free on all shirts": ("bogo", 50), "BOGO pizza": ("bogo", 50), "B1G1 burgers": ("bogo", 50),
            "1 வாங்கினால் 1 இலவசம்": ("bogo", 50), "Buy 2 get 1 free": ("b2g1", 33), "2+1 offer on sarees": ("b2g1", 33),
            "Buy 3 get 2": ("buy_get", 40), "Upto 50% OFF": ("percent", 50), "Flat 30% discount + extra 10%": ("percent", 30),
            "Flat ₹100 off": ("flat", None), "Rs 200 off on 999": ("flat", None), "Chicken biryani combo": ("combo", None),
            "Free gift on purchase above 999": ("free_gift", None), "Biryani only ₹99": ("special_price", None),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(rules.detect_deal(text), expected)

    def test_does_not_guess_from_unrelated_text(self):
        for text in ["Free home delivery", "Fresh cakes daily", "Pongal special", "Sale 2025 + 1 year warranty", "", None]:
            with self.subTest(text=text):
                self.assertEqual(rules.detect_deal(text), (None, None))

    def test_owner_choice_wins_and_detection_is_marked_auto(self):
        self.assertEqual(rules.owner_or_detected_deal("bogo", None, "Diwali sale"), ("bogo", "owner", 50))
        self.assertEqual(rules.owner_or_detected_deal("percent", None, "40% off"), ("percent", "owner", 40))
        self.assertEqual(rules.owner_or_detected_deal("flat", 20, "Buy 2 get 1"), ("flat", "owner", 20))
        self.assertEqual(rules.owner_or_detected_deal(None, None, "Buy 2 get 1"), ("b2g1", "auto", 33))
        self.assertEqual(rules.owner_or_detected_deal(None, None, "New arrivals"), (None, "auto", None))

    def test_choices_are_validated(self):
        self.assertIsNone(rules.deal_type("auto"))
        self.assertEqual(rules.deal_type("combo"), "combo")
        with self.assertRaises(rules.RuleError):
            rules.deal_type("mega")
        with self.assertRaises(rules.RuleError):
            rules.discount_pct(99)

    def test_background_classification_never_overwrites_an_owner_choice(self):
        service = (ROOT / "app/features/offers/service.py").read_text()
        job = service.split("async def classify_unsorted_offers(", 1)[1].split("\n\n\n", 1)[0]
        self.assertIn("Offer.id == offer_id, Offer.deal_source.is_(None)", job)

    def test_the_page_lists_the_same_deal_types(self):
        script = (ROOT.parent / "frontend/assets/offers.js").read_text()
        listed = re.search(r"const DEAL_TYPES = \{([^}]*)\}", script).group(1)
        self.assertEqual(tuple(re.findall(r"(\w+):", listed)), rules.DEAL_TYPES)
        schema = (ROOT.parent / "db/schema.sql").read_text()
        for key in rules.DEAL_TYPES:
            self.assertIn(f"'{key}'", schema.split("offers_deal_type_check", 1)[1].split("\n", 2)[1])


class RatingTests(unittest.TestCase):
    def test_rating_is_public_only_when_the_owner_shows_it_with_enough_reviews(self):
        self.assertEqual(rules.public_rating(True, 4.56, 12), (4.6, 12))
        self.assertIsNone(rules.public_rating(False, 4.6, 12))
        self.assertIsNone(rules.public_rating(True, 5.0, rules.RATING_MIN_REVIEWS - 1))
        self.assertIsNone(rules.public_rating(True, None, 0))

    def test_rating_is_kept_in_step_with_reviews_and_older_apps_keep_the_choice(self):
        service = (ROOT / "app/features/offers/service.py").read_text()
        add = service.split("async def add_review(", 1)[1].split("\n\n\n", 1)[0]
        remove = service.split("async def delete_review(", 1)[1].split("\n\n\n", 1)[0]
        self.assertIn("await refresh_rating(session, shop.id)", add)
        self.assertIn("await refresh_rating(session, review.shop_id)", remove)
        self.assertIn('{"show_rating"} if payload.show_rating is None', service)
        terms = (ROOT.parent / "frontend/pages/terms.html").read_text()
        self.assertIn("average star rating", terms)


class RedeemTests(unittest.TestCase):
    """ "First N customers" offers: limit, full state and the customer's optional email."""

    def test_limit_cannot_go_below_customers_already_recorded(self):
        self.assertIsNone(rules.redeem_limit(None, 40))
        self.assertEqual(rules.redeem_limit(100, 40), 100)
        self.assertEqual(rules.redeem_limit(40, 40), 40)
        with self.assertRaises(rules.RuleError):
            rules.redeem_limit(39, 40)

    def test_full_only_when_limited_and_every_spot_taken(self):
        self.assertFalse(rules.redeem_full(None, 500))
        self.assertFalse(rules.redeem_full(100, 99))
        self.assertTrue(rules.redeem_full(100, 100))
        self.assertIn("sold_out", rules.LIVE_STATES)
        self.assertNotIn("sold_out", rules.OPEN_STATES)

    def test_customer_email_is_optional_and_lowercase(self):
        self.assertIsNone(rules.customer_email("  "))
        self.assertIsNone(rules.customer_email(None))
        self.assertEqual(rules.customer_email(" Priya.K@Yahoo.CO.IN "), "priya.k@yahoo.co.in")
        for bad in ["priya", "priya@", "a b@x.com", "x@y"]:
            with self.subTest(bad=bad), self.assertRaises(rules.RuleError):
                rules.customer_email(bad)

    def test_customer_mobile_must_be_a_mobile(self):
        self.assertEqual(rules.phone_number("+91 98765 43210", mobile=True), "9876543210")
        with self.assertRaises(rules.RuleError):
            rules.phone_number("4142234567", mobile=True)

    def test_frontend_knows_every_live_state(self):
        script = (ROOT.parent / "frontend/assets/offers.js").read_text()
        icons = script.split("const STATE_ICONS = {", 1)[1].split("};", 1)[0]
        for state in rules.LIVE_STATES:
            with self.subTest(state=state):
                self.assertRegex(icons, rf"\b{state}:")


class WiringTests(unittest.TestCase):
    def test_offer_endpoints_are_rate_limited(self):
        sys.path.insert(0, str(ROOT))
        from app.core.protection import rules_for
        names = lambda method, path: {rule.name for rule in rules_for(method, path)}  # noqa: E731
        self.assertIn("offer-vote", names("PUT", "/offers/7c1f/vote"))
        self.assertIn("offer-report", names("POST", "/offers/7c1f/report"))
        self.assertIn("offer-events", names("POST", "/offers/events"))
        self.assertIn("offer-events", names("POST", "/offers/shops/abc123xyz/events"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/offers"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/menu/pdf"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/qr/trial"))
        self.assertIn("offer-review", names("POST", "/offers/qr/abc123xyz/reviews"))
        self.assertIn("offer-loyalty-join", names("POST", "/offers/loyalty/cards"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/draws"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/draws/7c1f/pick"))
        self.assertIn("offer-events", names("POST", "/offers/shops/abc123xyz/events"))
        self.assertIn("offer-payments", names("POST", "/offers/owner/packs/order"))
        self.assertIn("offer-events", names("POST", "/offers/videos/7c1f/play"))
        self.assertIn("offer-events", names("POST", "/offers/videos/7c1f/share"))
        self.assertIn("offer-vote", names("PUT", "/offers/videos/7c1f/like"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/videos"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/shops/7c1f/packs/grant"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/offers/7c1f/banners"))
        self.assertIn("offer-upload", names("POST", "/offers/owner/offers/7c1f/images"))
        self.assertIn("offer-redeem", names("POST", "/offers/owner/offers/7c1f/redemptions"))
        self.assertIn("offer-code", names("POST", "/offers/7c1f/redeem-code"))
        self.assertEqual(names("GET", "/offers"), {"api"})

    def test_migration_schema_and_models_list_the_same_tables_and_columns(self):
        migration = (ROOT.parent / "db/migrations/038_local_offers.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        models = (ROOT / "app/models/offer.py").read_text()
        for table in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", migration):
            with self.subTest(table=table):
                self.assertIn(f"CREATE TABLE {table} (", schema)
                self.assertIn(f'__tablename__ = "{table}"', models)
                block = migration.split(f"CREATE TABLE IF NOT EXISTS {table} (", 1)[1].split("\n);", 1)[0]
                for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
                    self.assertRegex(models, rf"\b{column}: Mapped", f"{table}.{column} missing in the ORM")
        admin_tables = (ROOT.parent / "db/migrations/040_offer_admin_videos_banners.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/041_offer_images_pause.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/042_offer_free_publishes.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/043_offer_qr_reviews.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/044_offer_lucky_draw.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/045_offer_review_draw_contacts.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/047_offer_orders_loyalty.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/048_offer_tags.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/049_offer_redemptions.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/050_whatsapp_verified.sql").read_text()
        admin_tables += (ROOT.parent / "db/migrations/053_offer_deals_and_ratings.sql").read_text()
        for table in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", admin_tables):
            with self.subTest(table=table):
                self.assertIn(f"CREATE TABLE {table} (", schema)
                self.assertIn(f'__tablename__ = "{table}"', models)
                block = admin_tables.split(f"CREATE TABLE IF NOT EXISTS {table} (", 1)[1].split("\n);", 1)[0]
                for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
                    self.assertRegex(models, rf"\b{column}: Mapped", f"{table}.{column} missing in the ORM")
        for column in re.findall(r"ADD COLUMN IF NOT EXISTS ([a-z_]+) ", admin_tables.replace("ALTER TABLE offers ADD COLUMN", "ADD COLUMN")):
            with self.subTest(column=column):
                self.assertRegex(schema, rf"\n\s+{column} ")
                self.assertRegex(models, rf"\b{column}: Mapped")
        later = (ROOT.parent / "db/migrations/039_offer_daily_status.sql").read_text()
        offers_block = schema.split("CREATE TABLE offers (", 1)[1].split("\n);", 1)[0]
        for column in re.findall(r"ADD COLUMN IF NOT EXISTS ([a-z_]+) ", later):
            with self.subTest(column=column):
                self.assertRegex(offers_block, rf"\n\s+{column} ")
                self.assertRegex(models, rf"\b{column}: Mapped")


class ResponseModelTests(unittest.TestCase):
    """Every PublicShop(...) built in the service passes all its required fields (a missing one is a 500)."""

    @staticmethod
    def _required_fields(tree, name):
        import ast
        classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
        required, node = set(), classes[name]
        while node is not None:
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and item.value is None:
                    required.add(item.target.id)
            parents = [base.id for base in node.bases if isinstance(base, ast.Name) and base.id in classes]
            node = classes[parents[0]] if parents else None
        return required

    def test_public_shop_calls_pass_every_required_field(self):
        import ast
        schemas = ast.parse((ROOT / "app/features/offers/schemas.py").read_text())
        service = ast.parse((ROOT / "app/features/offers/service.py").read_text())
        required = self._required_fields(schemas, "PublicShop") - self._required_fields(schemas, "ShopBrief")
        calls = [node for node in ast.walk(service)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "PublicShop"]
        self.assertGreaterEqual(len(calls), 2)
        for call in calls:
            with self.subTest(line=call.lineno):
                self.assertEqual(required - {kw.arg for kw in call.keywords if kw.arg}, set())


if __name__ == "__main__":
    unittest.main()
