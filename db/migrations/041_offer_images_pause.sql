-- Namma Ooru Offers: up to 3 swipe images per offer, and turning an offer off/on.
-- The first image stays in offers.poster/thumb; offer_images holds the 2nd and 3rd.
-- paused_at: set while the owner/admin has turned the offer off (hidden from visitors; the end date keeps running).
-- Run on dev first, then production, after 040 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offers ADD COLUMN IF NOT EXISTS paused_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS offer_images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    position SMALLINT NOT NULL DEFAULT 1,
    image BYTEA NOT NULL,
    image_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS offer_images_offer_idx ON offer_images(offer_id, position);

ALTER TABLE offer_images ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_images FROM anon, authenticated;
GRANT ALL ON offer_images TO service_role;
