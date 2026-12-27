-- Namma Ooru Offers: "first N customers" offers.
-- * offers.redeem_limit (NULL = off, 1-10000), redeem_mode ('visit' = first to come to the shop, 'whatsapp' = booked
--   on WhatsApp) and redeem_count (customers recorded so far; the feed shows "37 of 100 claimed").
-- * offer_redemptions: each customer the owner records, by mobile (email optional). One per mobile per offer.
--   Deleted with the offer, and cleared when an ended offer is posted again.
-- Run on dev first, then production, after 048 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offers ADD COLUMN IF NOT EXISTS redeem_limit INTEGER;
ALTER TABLE offers ADD COLUMN IF NOT EXISTS redeem_mode VARCHAR(8) NOT NULL DEFAULT 'visit';
ALTER TABLE offers ADD COLUMN IF NOT EXISTS redeem_count INTEGER NOT NULL DEFAULT 0;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_redeem_limit_check CHECK (redeem_limit IS NULL OR redeem_limit BETWEEN 1 AND 10000);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_redeem_mode_check CHECK (redeem_mode IN ('visit', 'whatsapp'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_redeem_count_check CHECK (redeem_count >= 0);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS offer_redemptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    mobile CHAR(10) NOT NULL CONSTRAINT offer_redemptions_mobile_check CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    email VARCHAR(254),
    created_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_redemptions_mobile_key UNIQUE (offer_id, mobile)
);
CREATE INDEX IF NOT EXISTS offer_redemptions_offer_idx ON offer_redemptions(offer_id, created_at);
ALTER TABLE offer_redemptions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_redemptions FROM anon, authenticated;
GRANT ALL ON offer_redemptions TO service_role;
