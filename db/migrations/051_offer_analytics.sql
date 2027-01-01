-- RightOffers analytics: daily history for shop owners and the admin dashboard.
-- * offer_stats_daily: per offer per India day: card views (seen in the feed), opens (viewer) and shares.
--   No foreign key to offers, so an owner keeps the history after the poster is deleted.
-- * offer_shop_stats_daily: per shop per India day: shop page views, calls, WhatsApp, directions, shares, QR scans, orders.
-- * offer_shop_reach: per shop per India day: activity by India hour (kind 'hour', key '00'-'23') and by the visitor's
--   postal district (kind 'area', key = first 3 PIN digits). No visitor ids are stored.
-- * offer_search_stats: per India day, anonymous: search words, category/product/tab taps, visitor district and hour of
--   feed loads (admin "what people look for").
-- * offer_results: a copy of an offer's results when the offer is deleted (owner delete or the hourly cleanup), for the
--   owner's "Past offers" history.
-- Counts are added in batches by the API every ~20 seconds. The hourly cleanup deletes rows older than 400 days
-- (results after 2 years).
-- Run on dev first, then production, after 050 and before deploying the matching backend. Safe to run twice.
CREATE TABLE IF NOT EXISTS offer_stats_daily (
    offer_id UUID NOT NULL,
    day DATE NOT NULL,
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    views INTEGER NOT NULL DEFAULT 0,
    opens INTEGER NOT NULL DEFAULT 0,
    shares INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (offer_id, day)
);
CREATE INDEX IF NOT EXISTS offer_stats_daily_shop_idx ON offer_stats_daily(shop_id, day);
CREATE INDEX IF NOT EXISTS offer_stats_daily_day_idx ON offer_stats_daily(day);

CREATE TABLE IF NOT EXISTS offer_shop_stats_daily (
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    day DATE NOT NULL,
    views INTEGER NOT NULL DEFAULT 0,
    calls INTEGER NOT NULL DEFAULT 0,
    whatsapp INTEGER NOT NULL DEFAULT 0,
    maps INTEGER NOT NULL DEFAULT 0,
    shares INTEGER NOT NULL DEFAULT 0,
    scans INTEGER NOT NULL DEFAULT 0,
    orders INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (shop_id, day)
);
CREATE INDEX IF NOT EXISTS offer_shop_stats_daily_day_idx ON offer_shop_stats_daily(day);

CREATE TABLE IF NOT EXISTS offer_shop_reach (
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    day DATE NOT NULL,
    kind VARCHAR(4) NOT NULL CONSTRAINT offer_shop_reach_kind_check CHECK (kind IN ('hour', 'area')),
    key VARCHAR(3) NOT NULL,
    hits INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (shop_id, day, kind, key)
);
CREATE INDEX IF NOT EXISTS offer_shop_reach_day_idx ON offer_shop_reach(day);

CREATE TABLE IF NOT EXISTS offer_search_stats (
    day DATE NOT NULL,
    kind VARCHAR(8) NOT NULL CONSTRAINT offer_search_stats_kind_check
        CHECK (kind IN ('search', 'category', 'product', 'tab', 'area', 'hour')),
    term VARCHAR(40) NOT NULL,
    hits INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, kind, term)
);

CREATE TABLE IF NOT EXISTS offer_results (
    offer_id UUID PRIMARY KEY,
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    title VARCHAR(80) NOT NULL,
    discount_label VARCHAR(24),
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    view_count INTEGER NOT NULL DEFAULT 0,
    click_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    like_count INTEGER NOT NULL DEFAULT 0,
    redeem_count INTEGER NOT NULL DEFAULT 0,
    archived_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_results_shop_idx ON offer_results(shop_id, ends_at DESC);

ALTER TABLE offer_stats_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_shop_stats_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_shop_reach ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_search_stats ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_results ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_stats_daily, offer_shop_stats_daily, offer_shop_reach, offer_search_stats, offer_results FROM anon, authenticated;
GRANT ALL ON offer_stats_daily, offer_shop_stats_daily, offer_shop_reach, offer_search_stats, offer_results TO service_role;
