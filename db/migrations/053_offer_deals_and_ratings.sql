-- Namma Ooru Offers deal types, discount filter and owner-approved public ratings.
-- * offer_shops.show_rating: the owner chose to show the average star rating of their table-QR reviews (default off;
--   review text always stays private). rating_avg / rating_count are kept up to date by the API (add/delete review,
--   hourly cleanup); the rating is shown only with 3 or more reviews.
-- * offers.deal_type: bogo, b2g1, buy_get, percent, flat, combo, free_gift, special_price (NULL = not a known kind).
-- * offers.deal_source: 'owner' (picked in the offer form; shown as is) or 'auto' (detected from the offer text; shown
--   with "may not be exact"). NULL = not classified yet; the API's hourly cleanup classifies those.
-- * offers.discount_pct: 1-95, for the "10%+ / 25%+ / 50%+" filter (Buy 1 Get 1 counts as 50%, Buy 2 Get 1 as 33%).
-- * offer_search_stats: 'deal' added, so the admin dashboard shows which deal types people tap.
-- Run on dev first, then production, after 052 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offers ADD COLUMN IF NOT EXISTS deal_type VARCHAR(13);
ALTER TABLE offers ADD COLUMN IF NOT EXISTS deal_source VARCHAR(5);
ALTER TABLE offers ADD COLUMN IF NOT EXISTS discount_pct SMALLINT;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_deal_type_check
        CHECK (deal_type IS NULL OR deal_type IN ('bogo', 'b2g1', 'buy_get', 'percent', 'flat', 'combo', 'free_gift', 'special_price'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_deal_source_check CHECK (deal_source IS NULL OR deal_source IN ('owner', 'auto'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_discount_pct_check CHECK (discount_pct IS NULL OR discount_pct BETWEEN 1 AND 95);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
CREATE INDEX IF NOT EXISTS offers_deal_idx ON offers(deal_type) WHERE deal_type IS NOT NULL;

ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS show_rating BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS rating_avg NUMERIC(2, 1);
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS rating_count INTEGER NOT NULL DEFAULT 0;
UPDATE offer_shops s SET rating_avg = r.avg_rating, rating_count = r.reviews
FROM (SELECT shop_id, round(avg(rating), 1) AS avg_rating, count(*)::integer AS reviews FROM offer_reviews GROUP BY shop_id) r
WHERE r.shop_id = s.id;

ALTER TABLE offer_search_stats DROP CONSTRAINT IF EXISTS offer_search_stats_kind_check;
ALTER TABLE offer_search_stats ADD CONSTRAINT offer_search_stats_kind_check
    CHECK (kind IN ('search', 'category', 'product', 'tab', 'area', 'hour', 'deal'));
