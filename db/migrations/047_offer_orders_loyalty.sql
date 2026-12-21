-- Namma Ooru Offers: WhatsApp orders (zero commission), loyalty cards, and likes/shares on offer videos.
-- * offer_shops: takes_orders (on by default), home_delivery, table_booking and order_note control the shop page's
--   "Order on WhatsApp" sheet; orders are not stored, only counted (order_count).
--   loyalty_mode ('visits' or 'spend', NULL = off) and loyalty_tiers (1-3 rewards: [{"need": 1000, "reward": "Dessert"}],
--   need = visits or rupees) set the shop's loyalty card.
-- * offer_loyalty_cards: a signed-in customer's card at a shop with their mobile (one per account and one per mobile per
--   shop). The owner finds it by mobile.
-- * offer_loyalty_entries: what the owner adds (earn: +1 visit or +bill rupees) and rewards given (claim: -need). unit
--   keeps visits and rupees apart if the owner switches mode. Each earn counts for 6 months; claims use the oldest first.
--   Entries and idle cards are deleted after 2 years.
-- * offer_videos: like_count and share_count (videos show in the feed like posters, with like and share);
--   offer_video_likes: one like per signed-in visitor per video.
-- Run on dev first, then production, after 046 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS takes_orders BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS home_delivery BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS table_booking BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS order_note VARCHAR(120) NOT NULL DEFAULT '';
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS order_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS loyalty_mode VARCHAR(6);
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS loyalty_tiers JSONB NOT NULL DEFAULT '[]'::jsonb;
DO $$ BEGIN
    ALTER TABLE offer_shops ADD CONSTRAINT offer_shops_loyalty_mode_check CHECK (loyalty_mode IS NULL OR loyalty_mode IN ('visits', 'spend'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS offer_loyalty_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    mobile CHAR(10) NOT NULL CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    name VARCHAR(40) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_loyalty_cards_mobile_key UNIQUE (shop_id, mobile),
    CONSTRAINT offer_loyalty_cards_user_key UNIQUE (shop_id, auth_user_id)
);
CREATE INDEX IF NOT EXISTS offer_loyalty_cards_user_idx ON offer_loyalty_cards(auth_user_id);
CREATE INDEX IF NOT EXISTS offer_loyalty_cards_shop_idx ON offer_loyalty_cards(shop_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS offer_loyalty_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    card_id UUID NOT NULL REFERENCES offer_loyalty_cards(id) ON DELETE CASCADE,
    unit VARCHAR(6) NOT NULL CHECK (unit IN ('visits', 'spend')),
    kind VARCHAR(5) NOT NULL CHECK (kind IN ('earn', 'claim')),
    amount INTEGER NOT NULL CHECK (amount <> 0),
    reward VARCHAR(80) NOT NULL DEFAULT '',
    note VARCHAR(40) NOT NULL DEFAULT '',
    created_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_loyalty_entries_card_idx ON offer_loyalty_entries(card_id, created_at);

ALTER TABLE offer_videos ADD COLUMN IF NOT EXISTS like_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE offer_videos ADD COLUMN IF NOT EXISTS share_count INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS offer_video_likes (
    video_id UUID NOT NULL REFERENCES offer_videos(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, auth_user_id)
);
CREATE INDEX IF NOT EXISTS offer_video_likes_user_idx ON offer_video_likes(auth_user_id);

ALTER TABLE offer_loyalty_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_loyalty_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_video_likes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_loyalty_cards, offer_loyalty_entries, offer_video_likes FROM anon, authenticated;
GRANT ALL ON offer_loyalty_cards, offer_loyalty_entries, offer_video_likes TO service_role;
