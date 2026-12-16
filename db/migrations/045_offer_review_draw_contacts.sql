-- Namma Ooru Offers: lucky draw entries come only from the review form, one per mobile per draw, and customers who
-- leave their mobile (with consent) become the shop's customer list for future offers.
-- * offer_draw_entries: review_id links the entry to its review; (draw_id, mobile) is now unique.
-- * offer_shop_contacts: one row per shop + mobile, with consent time and visit count. Deleted 2 years after the
--   customer's last visit.
-- Run on dev first, then production, after 044 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offer_draw_entries ADD COLUMN IF NOT EXISTS review_id UUID REFERENCES offer_reviews(id) ON DELETE SET NULL;

-- Older test data may hold the same mobile twice in one draw: keep the first entry (or the winner) and drop the rest.
DELETE FROM offer_draw_entries e
USING offer_draw_entries keep
WHERE e.draw_id = keep.draw_id AND e.mobile = keep.mobile AND e.id <> keep.id
  AND (keep.created_at, keep.id) < (e.created_at, e.id)
  AND NOT EXISTS (SELECT 1 FROM offer_draws d WHERE d.winner_entry_id = e.id);
DROP INDEX IF EXISTS offer_draw_entries_mobile_idx;
CREATE UNIQUE INDEX IF NOT EXISTS offer_draw_entries_mobile_key ON offer_draw_entries(draw_id, mobile);

CREATE TABLE IF NOT EXISTS offer_shop_contacts (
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
CREATE INDEX IF NOT EXISTS offer_shop_contacts_shop_idx ON offer_shop_contacts(shop_id, last_seen_at DESC);

ALTER TABLE offer_shop_contacts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_shop_contacts FROM anon, authenticated;
GRANT ALL ON offer_shop_contacts TO service_role;
