-- Oor Offers: local shop offer posters by PIN code. Shops pay ₹99 (Razorpay) for poster slots for 30 days,
-- ₹49 boosts one offer to the top of its area. Signed-in visitors like/dislike (dislikes are admin-only) and report.
-- Posters and menu cards are stored compressed in the database (WebP/JPEG/PNG, PDF for menus).
-- Run on dev first, then production, before deploying the matching backend. Safe to run twice.

CREATE TABLE IF NOT EXISTS offer_shops (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_auth_id UUID NOT NULL,
    slug VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL,
    category VARCHAR(24) NOT NULL,
    about VARCHAR(300) NOT NULL DEFAULT '',
    phone VARCHAR(10) NOT NULL,
    whatsapp VARCHAR(10),
    address VARCHAR(200) NOT NULL,
    area VARCHAR(100) NOT NULL DEFAULT '',
    district VARCHAR(100) NOT NULL DEFAULT '',
    pincode CHAR(6) NOT NULL CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    maps_url VARCHAR(500),
    order_url VARCHAR(500),
    profile_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    admin_note VARCHAR(300),
    view_count INTEGER NOT NULL DEFAULT 0,
    call_count INTEGER NOT NULL DEFAULT 0,
    whatsapp_count INTEGER NOT NULL DEFAULT 0,
    maps_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_shops_owner_idx ON offer_shops(owner_auth_id);
CREATE INDEX IF NOT EXISTS offer_shops_pincode_idx ON offer_shops(pincode);

CREATE TABLE IF NOT EXISTS offer_packs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    owner_auth_id UUID NOT NULL,
    kind VARCHAR(8) NOT NULL DEFAULT 'posters' CHECK (kind IN ('posters', 'boost')),
    offer_id UUID,
    amount_paise INTEGER NOT NULL CHECK (amount_paise >= 100),
    slots INTEGER NOT NULL DEFAULT 0,
    days INTEGER NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid')),
    razorpay_order_id VARCHAR(64) UNIQUE,
    razorpay_payment_id VARCHAR(64) UNIQUE,
    paid_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (slots >= 0 AND days > 0)
);
CREATE INDEX IF NOT EXISTS offer_packs_shop_idx ON offer_packs(shop_id, status, expires_at);

CREATE TABLE IF NOT EXISTS offers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(16) NOT NULL UNIQUE,
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    pack_id UUID NOT NULL REFERENCES offer_packs(id) ON DELETE CASCADE,
    title VARCHAR(80) NOT NULL,
    details VARCHAR(400) NOT NULL DEFAULT '',
    discount_label VARCHAR(24) NOT NULL DEFAULT '',
    coupon_code VARCHAR(24),
    order_url VARCHAR(500),
    video_url VARCHAR(500),
    festival VARCHAR(20),
    poster BYTEA NOT NULL,
    poster_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    boosted_until TIMESTAMPTZ,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    hidden_reason VARCHAR(200),
    auto_check VARCHAR(8) NOT NULL DEFAULT 'skipped' CHECK (auto_check IN ('clean', 'skipped', 'error')),
    like_count INTEGER NOT NULL DEFAULT 0,
    dislike_count INTEGER NOT NULL DEFAULT 0,
    report_count INTEGER NOT NULL DEFAULT 0,
    view_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    click_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE INDEX IF NOT EXISTS offers_live_idx ON offers(status, ends_at);
CREATE INDEX IF NOT EXISTS offers_shop_idx ON offers(shop_id, ends_at);
CREATE INDEX IF NOT EXISTS offers_pack_idx ON offers(pack_id);

CREATE TABLE IF NOT EXISTS offer_votes (
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    value SMALLINT NOT NULL CHECK (value IN (-1, 1)),
    voted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (offer_id, auth_user_id)
);
CREATE INDEX IF NOT EXISTS offer_votes_recent_idx ON offer_votes(offer_id, voted_at);

CREATE TABLE IF NOT EXISTS offer_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    reason VARCHAR(12) NOT NULL CHECK (reason IN ('adult', 'abusive', 'fake', 'wrong_info', 'other')),
    note VARCHAR(300) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (offer_id, auth_user_id)
);

CREATE TABLE IF NOT EXISTS offer_menu_pages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    kind VARCHAR(8) NOT NULL CHECK (kind IN ('image', 'pdf')),
    content_type VARCHAR(32) NOT NULL,
    data BYTEA NOT NULL,
    size_bytes INTEGER NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_menu_pages_shop_idx ON offer_menu_pages(shop_id, position);

CREATE TABLE IF NOT EXISTS offer_members (
    auth_user_id UUID PRIMARY KEY,
    phone VARCHAR(10) CHECK (phone IS NULL OR phone ~ '^[6-9][0-9]{9}$'),
    pincode CHAR(6),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE offer_shops ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_packs ENABLE ROW LEVEL SECURITY;
ALTER TABLE offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_votes ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_menu_pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_members ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members FROM anon, authenticated;
GRANT ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members TO service_role;
