-- Namma Ooru Offers: admin-managed shops, admin-granted packs, owner offer videos and paid PIN-code banners.
-- Run on dev first, then production, after 039 and before deploying the matching backend. Safe to run twice.

-- Admin can add a shop for an owner by Gmail address; it moves to that owner when they sign in with the same email.
ALTER TABLE offer_shops ALTER COLUMN owner_auth_id DROP NOT NULL;
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS owner_email VARCHAR(254);
ALTER TABLE offer_shops DROP CONSTRAINT IF EXISTS offer_shops_owner_check;
ALTER TABLE offer_shops ADD CONSTRAINT offer_shops_owner_check CHECK (owner_auth_id IS NOT NULL OR owner_email IS NOT NULL);
CREATE INDEX IF NOT EXISTS offer_shops_unclaimed_idx ON offer_shops (lower(owner_email)) WHERE owner_auth_id IS NULL;

-- Packs can be given by an admin (owner paid cash/UPI, amount may be 0) and include video slots (3 by default).
ALTER TABLE offer_packs ALTER COLUMN owner_auth_id DROP NOT NULL;
ALTER TABLE offer_packs
    ADD COLUMN IF NOT EXISTS source VARCHAR(8) NOT NULL DEFAULT 'razorpay',
    ADD COLUMN IF NOT EXISTS note VARCHAR(200),
    ADD COLUMN IF NOT EXISTS granted_by_auth_id UUID,
    ADD COLUMN IF NOT EXISTS video_slots INTEGER NOT NULL DEFAULT 3;
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_amount_paise_check;
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_amount_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_amount_check CHECK (amount_paise >= 0 AND (amount_paise >= 100 OR source = 'admin'));
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_source_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_source_check CHECK (source IN ('razorpay', 'admin'));
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_video_slots_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_video_slots_check CHECK (video_slots >= 0);

-- Owner-uploaded offer videos (YouTube Shorts / Instagram Reels links; only the cover image is stored).
CREATE TABLE IF NOT EXISTS offer_videos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    pack_id UUID NOT NULL REFERENCES offer_packs(id) ON DELETE CASCADE,
    source_url VARCHAR(500) NOT NULL,
    platform VARCHAR(10) NOT NULL CHECK (platform IN ('youtube', 'instagram')),
    title VARCHAR(80) NOT NULL,
    description VARCHAR(300) NOT NULL DEFAULT '',
    cover BYTEA,
    cover_url VARCHAR(300),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    hidden_reason VARCHAR(200),
    play_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at),
    CHECK (cover IS NOT NULL OR cover_url IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS offer_videos_live_idx ON offer_videos(status, ends_at);
CREATE INDEX IF NOT EXISTS offer_videos_shop_idx ON offer_videos(shop_id, ends_at);
CREATE INDEX IF NOT EXISTS offer_videos_pack_idx ON offer_videos(pack_id);

-- Paid big-banner (spotlight) placements for one PIN code, set by an admin who collects the fee offline.
CREATE TABLE IF NOT EXISTS offer_banners (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    pincode CHAR(6) NOT NULL CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    amount_paise INTEGER NOT NULL DEFAULT 0 CHECK (amount_paise >= 0),
    note VARCHAR(200) NOT NULL DEFAULT '',
    created_by_auth_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE INDEX IF NOT EXISTS offer_banners_area_idx ON offer_banners(pincode, ends_at);
CREATE INDEX IF NOT EXISTS offer_banners_offer_idx ON offer_banners(offer_id);

ALTER TABLE offer_videos ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_banners ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_videos, offer_banners FROM anon, authenticated;
GRANT ALL ON offer_videos, offer_banners TO service_role;
