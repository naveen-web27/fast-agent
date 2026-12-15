-- Namma Ooru Offers: first offers free. A free pack (source = 'free', amount 0) is created automatically when a shop
-- publishes without a paid slot, up to OFFER_FREE_PUBLISHES per shop phone number / owner account, one running at a time.
-- free_phone keeps the shop phone the free offer was counted against, so editing the phone does not reset the count.
-- Run on dev first, then production, after 041 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offer_packs ADD COLUMN IF NOT EXISTS free_phone VARCHAR(10);

ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_amount_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_amount_check
    CHECK (amount_paise >= 0 AND (amount_paise >= 100 OR source IN ('admin', 'free')));
ALTER TABLE offer_packs DROP CONSTRAINT IF EXISTS offer_packs_source_check;
ALTER TABLE offer_packs ADD CONSTRAINT offer_packs_source_check CHECK (source IN ('razorpay', 'admin', 'free'));

CREATE INDEX IF NOT EXISTS offer_packs_free_phone_idx ON offer_packs(free_phone) WHERE source = 'free';
CREATE INDEX IF NOT EXISTS offer_packs_free_owner_idx ON offer_packs(owner_auth_id) WHERE source = 'free';
