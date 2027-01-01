"""RightOffers analytics (standard library only): the in-memory event buffer, search-term cleaning, batch summaries,
dashboard helpers, the events staying off the database per request, and migration 051 matching the schema and ORM."""
import importlib.util
import re
import sys
import unittest
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("offer_analytics", ROOT / "app/features/offers/analytics.py")
analytics = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = analytics
SPEC.loader.exec_module(analytics)

NOW = datetime(2027, 1, 14, 14, 0, tzinfo=timezone.utc)  # 19:30 India time
OFFER_A, OFFER_B = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002"


def buffer(max_keys=1000):
    return analytics.StatsBuffer(max_keys=max_keys, clock=lambda: analytics.ist_now(NOW))


class BufferTests(unittest.TestCase):
    def test_events_add_up_per_target_day_hour_and_district(self):
        stats = buffer()
        stats.offer_event("view", [OFFER_A, OFFER_B, OFFER_A], "636001")
        stats.offer_event("view", [OFFER_A], "636002")
        stats.offer_event("click", [OFFER_A])
        stats.shop_event("anbu1234", "call", "637001")
        events, searches = stats.take()
        self.assertEqual(events[("o", OFFER_A, "view", date(2027, 1, 14), 19, "636")], 2)
        self.assertEqual(events[("o", OFFER_B, "view", date(2027, 1, 14), 19, "636")], 1)
        self.assertEqual(events[("o", OFFER_A, "click", date(2027, 1, 14), 19, None)], 1)
        self.assertEqual(events[("s", "anbu1234", "call", date(2027, 1, 14), 19, "637")], 1)
        self.assertEqual(len(stats), 0, "take() empties the buffer")

    def test_unknown_kinds_are_refused(self):
        with self.assertRaises(ValueError):
            buffer().offer_event("call", [OFFER_A])
        with self.assertRaises(ValueError):
            buffer().shop_event("anbu1234", "like")

    def test_buffer_is_bounded_and_counts_what_it_drops(self):
        stats = buffer(max_keys=3)
        stats.offer_event("view", [f"{i:08d}-0000-4000-8000-000000000000" for i in range(5)])
        self.assertEqual(len(stats), 3)
        self.assertEqual(stats.dropped, 2)
        existing = next(iter(stats.take()[0]))
        stats.put_back(Counter({existing: 4}), Counter())
        self.assertEqual(stats.take()[0][existing], 4, "a failed write is retried on the next flush")

    def test_feed_loads_record_tab_hour_filters_search_and_district(self):
        stats = buffer()
        stats.feed("trending", "restaurant", "Biryani", "  Chicken   BIRYANI!! ", "636001")
        stats.feed("live", None, None, "9876543210", None)
        _, searches = stats.take()
        day = date(2027, 1, 14)
        self.assertEqual(searches[(day, "tab", "trending")], 1)
        self.assertEqual(searches[(day, "hour", "19")], 2)
        self.assertEqual(searches[(day, "category", "restaurant")], 1)
        self.assertEqual(searches[(day, "product", "biryani")], 1)
        self.assertEqual(searches[(day, "search", "chicken biryani")], 1)
        self.assertEqual(searches[(day, "area", "636")], 1)
        self.assertFalse(any(kind == "search" and "98765" in term for (_, kind, term) in searches), "phone numbers are not stored")


class HelperTests(unittest.TestCase):
    def test_search_terms_are_cleaned_and_private(self):
        self.assertEqual(analytics.search_term("  Saree   SALE "), "saree sale")
        self.assertEqual(analytics.search_term("பிரியாணி"), "பிரியாணி")
        self.assertIsNone(analytics.search_term("x"))
        self.assertIsNone(analytics.search_term("bill 10423"))
        self.assertIsNone(analytics.search_term("636001"))
        self.assertEqual(len(analytics.search_term("a" * 100)), 40)

    def test_area_is_the_postal_district_of_a_valid_pin(self):
        self.assertEqual(analytics.area_of("636001"), "636")
        self.assertIsNone(analytics.area_of("036001"))
        self.assertIsNone(analytics.area_of("63600"))
        self.assertIsNone(analytics.area_of(None))

    def test_summarize_builds_counters_daily_rows_and_reach(self):
        stats = buffer()
        stats.offer_event("view", [OFFER_A], "636001")
        stats.offer_event("view", [OFFER_A], "636001")
        stats.offer_event("share", [OFFER_A])
        stats.shop_event("anbu1234", "whatsapp")
        stats.feed("new")
        batch = analytics.summarize(*stats.take())
        day = date(2027, 1, 14)
        self.assertEqual(batch.offer_counters[OFFER_A], {"view_count": 2, "share_count": 1})
        self.assertEqual(batch.offer_daily[(OFFER_A, day)], {"views": 2, "shares": 1})
        self.assertEqual(batch.offer_reach[(OFFER_A, day, "hour", "19")], 3)
        self.assertEqual(batch.offer_reach[(OFFER_A, day, "area", "636")], 2)
        self.assertEqual(batch.shop_counters["anbu1234"], {"whatsapp_count": 1})
        self.assertEqual(batch.shop_daily[("anbu1234", day)], {"whatsapp": 1})
        self.assertEqual(batch.searches[(day, "tab", "new")], 1)
        self.assertTrue(batch)
        self.assertFalse(analytics.summarize(Counter(), Counter()))

    def test_columns_match_the_tables(self):
        schema = (ROOT.parent / "db/schema.sql").read_text()
        offers = schema.split("CREATE TABLE offers (", 1)[1].split("\n);", 1)[0]
        shops = schema.split("CREATE TABLE offer_shops (", 1)[1].split("\n);", 1)[0]
        daily = schema.split("CREATE TABLE offer_stats_daily (", 1)[1].split("\n);", 1)[0]
        shop_daily = schema.split("CREATE TABLE offer_shop_stats_daily (", 1)[1].split("\n);", 1)[0]
        for column in analytics.OFFER_COUNTER.values():
            self.assertRegex(offers, rf"\n\s+{column} ")
        for column in analytics.SHOP_COUNTER.values():
            self.assertRegex(shops, rf"\n\s+{column} ")
        for column in analytics.OFFER_DAILY.values():
            self.assertRegex(daily, rf"\n\s+{column} ")
        for column in analytics.SHOP_DAILY.values():
            self.assertRegex(shop_daily, rf"\n\s+{column} ")

    def test_periods_days_and_rates(self):
        self.assertEqual(analytics.period(date(2027, 1, 14), 7), (date(2027, 1, 8), date(2027, 1, 1), date(2027, 1, 7)))
        days = analytics.fill_days({date(2027, 1, 2): {"views": 5}}, date(2027, 1, 1), date(2027, 1, 3))
        self.assertEqual([d["day"].day for d in days], [1, 2, 3])
        self.assertEqual(analytics.add_up(days), {"views": 5})
        self.assertEqual(analytics.add_up(days, date(2027, 1, 3)), {})
        self.assertEqual(analytics.rate(1, 3), 33.3)
        self.assertIsNone(analytics.rate(1, 0))
        self.assertEqual(analytics.top({"b": 2, "a": 2, "c": 5}, 2), [("c", 5), ("a", 2)])

    def test_peak_window_finds_the_busiest_two_hours_and_wraps_midnight(self):
        hours = [0] * 24
        hours[19], hours[20], hours[12] = 10, 8, 15
        self.assertEqual(analytics.peak_window(hours), 19)
        hours = [0] * 24
        hours[23], hours[0] = 5, 5
        self.assertEqual(analytics.peak_window(hours), 23)
        self.assertIsNone(analytics.peak_window([0] * 24))


class WiringTests(unittest.TestCase):
    def test_counter_endpoints_use_the_buffer_not_a_database_session(self):
        router = (ROOT / "app/features/offers/router.py").read_text()
        for name in ("offer_events", "shop_events"):
            block = router.split(f"async def {name}(", 1)[1].split("\n\n\n", 1)[0]
            with self.subTest(endpoint=name):
                self.assertNotIn("get_db", block, "counters must not hold a pooled connection per event")
                self.assertIn("analytics.BUFFER.", block)

    def test_the_app_flushes_periodically_and_on_shutdown(self):
        main = (ROOT / "app/main.py").read_text()
        self.assertIn("run_stats_flush()", main)
        self.assertIn('@app.on_event("shutdown")', main)
        self.assertIn("await flush_stats_now()", main)

    def test_deleted_offers_keep_their_results(self):
        service = (ROOT / "app/features/offers/service.py").read_text()
        delete_offer = service.split("async def delete_offer(", 1)[1].split("\n\n\n", 1)[0]
        self.assertLess(delete_offer.index("archive_offers"), delete_offer.index("session.delete(offer)"))
        purge = service.split("async def purge(", 1)[1]
        self.assertLess(purge.index("archive_offers(ended)"), purge.index("delete(Offer).where(ended)"))

    def test_migration_schema_and_models_list_the_same_tables_and_columns(self):
        migration = (ROOT.parent / "db/migrations/051_offer_analytics.sql").read_text()
        schema = (ROOT.parent / "db/schema.sql").read_text()
        models = (ROOT / "app/models/offer.py").read_text()
        tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \(", migration)
        self.assertEqual(len(tables), 5)
        for table in tables:
            with self.subTest(table=table):
                self.assertIn(f"CREATE TABLE {table} (", schema)
                self.assertIn(f'__tablename__ = "{table}"', models)
                self.assertIn(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;", schema)
                self.assertRegex(schema, rf"REVOKE ALL ON [^;]*\b{table}\b[^;]*FROM anon, authenticated;")
                block = migration.split(f"CREATE TABLE IF NOT EXISTS {table} (", 1)[1].split("\n);", 1)[0]
                schema_block = schema.split(f"CREATE TABLE {table} (", 1)[1].split("\n);", 1)[0]
                for column in re.findall(r"^\s{4}([a-z_]+) ", block, re.M):
                    self.assertRegex(models, rf"\b{column}: Mapped", f"{table}.{column} missing in the ORM")
                    self.assertRegex(schema_block, rf"\n\s+{column} ", f"{table}.{column} missing in schema.sql")


if __name__ == "__main__":
    unittest.main()
