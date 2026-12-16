-- Namma Ooru Offers: table QR (menu + private customer reviews) and the QR plan.
-- * offer_packs.kind 'qr' = the QR plan (₹99 for 90 days via Razorpay, or a 30-day free trial with source 'free').
--   The menu QR keeps working without a plan; only reviews need one.
-- * offer_shops: scan_count, an optional Google review link, and when the owner last read their reviews.
-- * offer_reviews: star rating + comment sent from the QR page without login. Only the shop owner sees them.
-- Run on dev first, then production, after 042 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_kind_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_kind_check CHECK (kind IN ('posters', 'boost', 'qr'));
CREATE INDEX IF NOT EXISTS offer_packs_free_qr_idx ON offer_packs(free_phone) WHERE source = 'free' AND kind = 'qr';

ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS scan_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS google_review_url VARCHAR(500);
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS reviews_seen_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS offer_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment VARCHAR(500) NOT NULL DEFAULT '',
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_reviews_shop_idx ON offer_reviews(shop_id, created_at DESC);
CREATE INDEX IF NOT EXISTS offer_reviews_client_idx ON offer_reviews(shop_id, client_key, created_at DESC);

ALTER TABLE offer_reviews ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_reviews FROM anon, authenticated;
GRANT ALL ON offer_reviews TO service_role;
