-- RightConnect schema · Namma Ooru Offers
-- Shops, packs, offers, votes, reports, menus, members, videos, banners, swipe images, table-QR reviews, lucky draws and the shop customer list.
-- Edit this file together with every migration that changes these tables, then run
--   python3 db/scripts/build_schema.py
-- to rebuild db/schema.sql (the single file used for a fresh database).

-- Namma Ooru Offers (migration 038): local shop offer posters by PIN code, paid poster packs and boosts, likes/dislikes
-- (dislikes admin-only), reports and menu cards. Images and PDFs are stored compressed in the database.
CREATE TABLE offer_shops (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- NULL until an admin-added shop is claimed by signing in with owner_email (migration 040).
    owner_auth_id UUID,
    owner_email VARCHAR(254),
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
    -- Table QR (migration 043): scans, optional Google review link, last time the owner read reviews.
    scan_count INTEGER NOT NULL DEFAULT 0,
    google_review_url VARCHAR(500),
    reviews_seen_at TIMESTAMPTZ,
    -- WhatsApp orders (migration 047): orders are sent on WhatsApp and only counted, never stored.
    takes_orders BOOLEAN NOT NULL DEFAULT true,
    home_delivery BOOLEAN NOT NULL DEFAULT false,
    table_booking BOOLEAN NOT NULL DEFAULT false,
    order_note VARCHAR(120) NOT NULL DEFAULT '',
    order_count INTEGER NOT NULL DEFAULT 0,
    -- Loyalty card (migration 047): 'visits' or 'spend' (NULL = off) and 1-3 rewards [{"need": 1000, "reward": "Dessert"}].
    loyalty_mode VARCHAR(6),
    loyalty_tiers JSONB NOT NULL DEFAULT '[]'::jsonb,
    -- Set while the shop's phone or WhatsApp is its owner's WhatsApp-verified mobile (migration 050): "Verified shop".
    phone_verified_at TIMESTAMPTZ,
    -- Public star rating (migration 053): only when the owner turns it on and there are 3+ reviews; the average and
    -- count of the table-QR reviews are kept here by the API. Review text stays private.
    show_rating BOOLEAN NOT NULL DEFAULT false,
    rating_avg NUMERIC(2, 1),
    rating_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_shops_owner_check CHECK (owner_auth_id IS NOT NULL OR owner_email IS NOT NULL),
    CONSTRAINT offer_shops_loyalty_mode_check CHECK (loyalty_mode IS NULL OR loyalty_mode IN ('visits', 'spend'))
);
CREATE INDEX offer_shops_owner_idx ON offer_shops(owner_auth_id);
CREATE INDEX offer_shops_unclaimed_idx ON offer_shops (lower(owner_email)) WHERE owner_auth_id IS NULL;
CREATE INDEX offer_shops_pincode_idx ON offer_shops(pincode);

CREATE TABLE offer_packs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    owner_auth_id UUID,
    -- 'admin' = given by an admin who collected the fee offline (amount may be 0); migration 040.
    -- 'free' = one of the first free offers; free_phone is the shop phone it was counted against (migration 042).
    -- With kind 'qr' (migration 043), 'free' is the 30-day QR trial.
    source VARCHAR(8) NOT NULL DEFAULT 'razorpay',
    free_phone VARCHAR(10),
    note VARCHAR(200),
    granted_by_auth_id UUID,
    video_slots INTEGER NOT NULL DEFAULT 3,
    kind VARCHAR(8) NOT NULL DEFAULT 'posters',
    offer_id UUID,
    amount_paise INTEGER NOT NULL,
    slots INTEGER NOT NULL DEFAULT 0,
    days INTEGER NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid')),
    razorpay_order_id VARCHAR(64) UNIQUE,
    razorpay_payment_id VARCHAR(64) UNIQUE,
    paid_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (slots >= 0 AND days > 0),
    CONSTRAINT offer_packs_amount_check CHECK (amount_paise >= 0 AND (amount_paise >= 100 OR source IN ('admin', 'free'))),
    CONSTRAINT offer_packs_source_check CHECK (source IN ('razorpay', 'admin', 'free')),
    CONSTRAINT offer_packs_kind_check CHECK (kind IN ('posters', 'boost', 'qr')),
    CONSTRAINT offer_packs_video_slots_check CHECK (video_slots >= 0)
);
CREATE INDEX offer_packs_shop_idx ON offer_packs(shop_id, status, expires_at);
CREATE INDEX offer_packs_free_phone_idx ON offer_packs(free_phone) WHERE source = 'free';
CREATE INDEX offer_packs_free_owner_idx ON offer_packs(owner_auth_id) WHERE source = 'free';
CREATE INDEX offer_packs_free_qr_idx ON offer_packs(free_phone) WHERE source = 'free' AND kind = 'qr';

CREATE TABLE offers (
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
    -- Up to 8 lowercase product-type tags picked by the owner (migration 048), e.g. {biryani,grill}.
    tags VARCHAR(24)[] NOT NULL DEFAULT '{}',
    -- "First N customers" (migration 049): NULL = off; 'visit' = first to come, 'whatsapp' = booked on WhatsApp.
    -- redeem_count = rows in offer_redemptions, kept here for the feed.
    redeem_limit INTEGER,
    redeem_mode VARCHAR(8) NOT NULL DEFAULT 'visit',
    redeem_count INTEGER NOT NULL DEFAULT 0,
    -- Deal type (migration 053): owner-picked ('owner') or detected from the text ('auto'); NULL source = not classified
    -- yet. discount_pct drives the "25%+" filter (Buy 1 Get 1 = 50).
    deal_type VARCHAR(13),
    deal_source VARCHAR(5),
    discount_pct SMALLINT,
    poster BYTEA NOT NULL,
    poster_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    boosted_until TIMESTAMPTZ,
    -- Daily hours in India time (migration 039); both NULL = live all day.
    open_time TIME,
    close_time TIME,
    -- Owner's status for one India date; ignored on other days, so it resets by itself.
    today_status VARCHAR(12),
    today_status_date DATE,
    today_starts_at TIME,
    -- Set while the offer is turned off (migration 041): hidden from visitors, end date keeps running.
    paused_at TIMESTAMPTZ,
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
    CHECK (ends_at > starts_at),
    CONSTRAINT offers_daily_hours_check
        CHECK ((open_time IS NULL AND close_time IS NULL) OR (open_time IS NOT NULL AND close_time IS NOT NULL AND close_time > open_time)),
    CONSTRAINT offers_today_status_check
        CHECK (today_status IS NULL OR today_status IN ('out_of_stock', 'crowded', 'ending_soon', 'starts_at')),
    CONSTRAINT offers_tags_check CHECK (cardinality(tags) <= 8),
    CONSTRAINT offers_redeem_limit_check CHECK (redeem_limit IS NULL OR redeem_limit BETWEEN 1 AND 10000),
    CONSTRAINT offers_redeem_mode_check CHECK (redeem_mode IN ('visit', 'whatsapp')),
    CONSTRAINT offers_redeem_count_check CHECK (redeem_count >= 0),
    CONSTRAINT offers_deal_type_check
        CHECK (deal_type IS NULL OR deal_type IN ('bogo', 'b2g1', 'buy_get', 'percent', 'flat', 'combo', 'free_gift', 'special_price')),
    CONSTRAINT offers_deal_source_check CHECK (deal_source IS NULL OR deal_source IN ('owner', 'auto')),
    CONSTRAINT offers_discount_pct_check CHECK (discount_pct IS NULL OR discount_pct BETWEEN 1 AND 95)
);
CREATE INDEX offers_live_idx ON offers(status, ends_at);
CREATE INDEX offers_shop_idx ON offers(shop_id, ends_at);
CREATE INDEX offers_pack_idx ON offers(pack_id);
CREATE INDEX offers_tags_idx ON offers USING GIN (tags);
CREATE INDEX offers_deal_idx ON offers(deal_type) WHERE deal_type IS NOT NULL;

-- Customers who got a "first N customers" offer, recorded by the owner (migration 049). One per mobile per offer;
-- deleted with the offer and cleared when an ended offer is posted again.
CREATE TABLE offer_redemptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    mobile CHAR(10) NOT NULL CONSTRAINT offer_redemptions_mobile_check CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    email VARCHAR(254),
    created_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Claim codes (migration 050): a customer with a WhatsApp-verified mobile gets a 6-digit code and the owner enters
    -- it. confirmed_at NULL = code not used yet (does not count); rows typed in by the owner are confirmed at once.
    auth_user_id UUID,
    code CHAR(6) CONSTRAINT offer_redemptions_code_check CHECK (code IS NULL OR code ~ '^[0-9]{6}$'),
    confirmed_at TIMESTAMPTZ,
    CONSTRAINT offer_redemptions_mobile_key UNIQUE (offer_id, mobile),
    CONSTRAINT offer_redemptions_confirmed_check CHECK (code IS NOT NULL OR confirmed_at IS NOT NULL)
);
CREATE INDEX offer_redemptions_offer_idx ON offer_redemptions(offer_id, created_at);
CREATE UNIQUE INDEX offer_redemptions_code_key ON offer_redemptions(offer_id, code) WHERE code IS NOT NULL;
CREATE UNIQUE INDEX offer_redemptions_user_key ON offer_redemptions(offer_id, auth_user_id) WHERE auth_user_id IS NOT NULL;

CREATE TABLE offer_votes (
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    value SMALLINT NOT NULL CHECK (value IN (-1, 1)),
    voted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (offer_id, auth_user_id)
);
CREATE INDEX offer_votes_recent_idx ON offer_votes(offer_id, voted_at);

CREATE TABLE offer_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    reason VARCHAR(12) NOT NULL CHECK (reason IN ('adult', 'abusive', 'fake', 'wrong_info', 'other')),
    note VARCHAR(300) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (offer_id, auth_user_id)
);

CREATE TABLE offer_menu_pages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    kind VARCHAR(8) NOT NULL CHECK (kind IN ('image', 'pdf')),
    content_type VARCHAR(32) NOT NULL,
    data BYTEA NOT NULL,
    size_bytes INTEGER NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_menu_pages_shop_idx ON offer_menu_pages(shop_id, position);

-- Private customer reviews from the table QR (migration 043). Only the shop owner reads them.
CREATE TABLE offer_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment VARCHAR(500) NOT NULL DEFAULT '',
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_reviews_shop_idx ON offer_reviews(shop_id, created_at DESC);
CREATE INDEX offer_reviews_client_idx ON offer_reviews(shop_id, client_key, created_at DESC);

-- Lucky draw on the table QR page (migration 044): one open draw per shop; entries = bill number + mobile + consent.
CREATE TABLE offer_draws (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    prize VARCHAR(80) NOT NULL,
    details VARCHAR(300) NOT NULL DEFAULT '',
    status VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'cancelled')),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    winner_entry_id UUID,
    picked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE INDEX offer_draws_shop_idx ON offer_draws(shop_id, created_at DESC);
CREATE UNIQUE INDEX offer_draws_one_open_idx ON offer_draws(shop_id) WHERE status = 'open';

CREATE TABLE offer_draw_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    draw_id UUID NOT NULL REFERENCES offer_draws(id) ON DELETE CASCADE,
    bill_no VARCHAR(24) NOT NULL,
    mobile CHAR(10) NOT NULL CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    disqualified BOOLEAN NOT NULL DEFAULT false,
    consent_at TIMESTAMPTZ NOT NULL,
    -- The review the entry was sent with (migration 045): rating + review + bill + mobile are all needed.
    review_id UUID REFERENCES offer_reviews(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_draw_entries_bill_key UNIQUE (draw_id, bill_no)
);
-- One entry per mobile per draw (migration 045).
CREATE UNIQUE INDEX offer_draw_entries_mobile_key ON offer_draw_entries(draw_id, mobile);

-- The shop's customer list (migration 045): mobiles left on the table-QR review form with consent for offers.
CREATE TABLE offer_shop_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    mobile CHAR(10) NOT NULL CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    name VARCHAR(40) NOT NULL DEFAULT '',
    visits INTEGER NOT NULL DEFAULT 1,
    consent_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_shop_contacts_mobile_key UNIQUE (shop_id, mobile)
);
CREATE INDEX offer_shop_contacts_shop_idx ON offer_shop_contacts(shop_id, last_seen_at DESC);

-- Loyalty cards (migration 047): a signed-in customer's card at a shop with their mobile (one per account and per
-- mobile per shop); the owner finds it by mobile and adds entries (earn: +1 visit or +bill rupees; claim: -need when a
-- reward is given). Earns count for 6 months, claims use the oldest first. Deleted after 2 years.
CREATE TABLE offer_loyalty_cards (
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
CREATE INDEX offer_loyalty_cards_user_idx ON offer_loyalty_cards(auth_user_id);
CREATE INDEX offer_loyalty_cards_shop_idx ON offer_loyalty_cards(shop_id, updated_at DESC);

CREATE TABLE offer_loyalty_entries (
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
CREATE INDEX offer_loyalty_entries_card_idx ON offer_loyalty_entries(card_id, created_at);

CREATE TABLE offer_members (
    auth_user_id UUID PRIMARY KEY,
    phone VARCHAR(10) CHECK (phone IS NULL OR phone ~ '^[6-9][0-9]{9}$'),
    pincode CHAR(6),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Owner-uploaded offer videos (migration 040) (YouTube Shorts / Instagram Reels links; only the cover image is stored).
CREATE TABLE offer_videos (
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
    -- Likes and shares (migration 047): videos show in the feed like posters.
    like_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at),
    CHECK (cover IS NOT NULL OR cover_url IS NOT NULL)
);
CREATE INDEX offer_videos_live_idx ON offer_videos(status, ends_at);
CREATE INDEX offer_videos_shop_idx ON offer_videos(shop_id, ends_at);
CREATE INDEX offer_videos_pack_idx ON offer_videos(pack_id);

-- One like per signed-in visitor per offer video (migration 047).
CREATE TABLE offer_video_likes (
    video_id UUID NOT NULL REFERENCES offer_videos(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, auth_user_id)
);
CREATE INDEX offer_video_likes_user_idx ON offer_video_likes(auth_user_id);

-- Paid big-banner (migration 040) (spotlight) placements for one PIN code, set by an admin who collects the fee offline.
CREATE TABLE offer_banners (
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
CREATE INDEX offer_banners_area_idx ON offer_banners(pincode, ends_at);
CREATE INDEX offer_banners_offer_idx ON offer_banners(offer_id);

-- 2nd and 3rd swipe images of an offer (migration 041); the 1st stays in offers.poster/thumb.
CREATE TABLE offer_images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    position SMALLINT NOT NULL DEFAULT 1,
    image BYTEA NOT NULL,
    image_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_images_offer_idx ON offer_images(offer_id, position);

-- Analytics (migration 051): daily counts added in batches by the API; no visitor ids. offer_stats_daily and
-- offer_results have no foreign key to offers, so the history stays after a poster is deleted.
CREATE TABLE offer_stats_daily (
    offer_id UUID NOT NULL,
    day DATE NOT NULL,
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    views INTEGER NOT NULL DEFAULT 0,
    opens INTEGER NOT NULL DEFAULT 0,
    shares INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (offer_id, day)
);
CREATE INDEX offer_stats_daily_shop_idx ON offer_stats_daily(shop_id, day);
CREATE INDEX offer_stats_daily_day_idx ON offer_stats_daily(day);

CREATE TABLE offer_shop_stats_daily (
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
CREATE INDEX offer_shop_stats_daily_day_idx ON offer_shop_stats_daily(day);

-- Activity by India hour (kind 'hour', key '00'-'23') and visitor postal district (kind 'area', first 3 PIN digits).
CREATE TABLE offer_shop_reach (
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    day DATE NOT NULL,
    kind VARCHAR(4) NOT NULL CONSTRAINT offer_shop_reach_kind_check CHECK (kind IN ('hour', 'area')),
    key VARCHAR(3) NOT NULL,
    hits INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (shop_id, day, kind, key)
);
CREATE INDEX offer_shop_reach_day_idx ON offer_shop_reach(day);

-- Anonymous feed searches and taps for the admin dashboard.
CREATE TABLE offer_search_stats (
    day DATE NOT NULL,
    kind VARCHAR(8) NOT NULL CONSTRAINT offer_search_stats_kind_check
        CHECK (kind IN ('search', 'category', 'product', 'tab', 'area', 'hour', 'deal')),
    term VARCHAR(40) NOT NULL,
    hits INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, kind, term)
);

-- An offer's results, copied when the offer is deleted (owner's "Past offers").
CREATE TABLE offer_results (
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
CREATE INDEX offer_results_shop_idx ON offer_results(shop_id, ends_at DESC);

ALTER TABLE offer_shops ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_packs ENABLE ROW LEVEL SECURITY;
ALTER TABLE offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_votes ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_menu_pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_videos ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_banners ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_draws ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_draw_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_shop_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_loyalty_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_loyalty_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_video_likes ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_redemptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_stats_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_shop_stats_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_shop_reach ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_search_stats ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_results ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members, offer_videos,
    offer_banners, offer_images, offer_reviews, offer_draws, offer_draw_entries, offer_shop_contacts, offer_loyalty_cards,
    offer_loyalty_entries, offer_video_likes, offer_redemptions, offer_stats_daily, offer_shop_stats_daily, offer_shop_reach,
    offer_search_stats, offer_results FROM anon, authenticated;
GRANT ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members, offer_videos,
    offer_banners, offer_images, offer_reviews, offer_draws, offer_draw_entries, offer_shop_contacts, offer_loyalty_cards,
    offer_loyalty_entries, offer_video_likes, offer_redemptions, offer_stats_daily, offer_shop_stats_daily, offer_shop_reach,
    offer_search_stats, offer_results TO service_role;
