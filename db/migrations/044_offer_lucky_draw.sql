-- Namma Ooru Offers: lucky draw on the table QR page.
-- * offer_draws: one open draw per shop (prize, end time). The owner picks a winner at random on the server.
-- * offer_draw_entries: bill number (once per draw) + mobile + consent, sent from the QR page without login.
--   Owners see masked mobiles except the winner. Draws and their entries are deleted 90 days after they end.
-- Run on dev first, then production, after 043 and before deploying the matching backend. Safe to run twice.
CREATE TABLE IF NOT EXISTS offer_draws (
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
CREATE INDEX IF NOT EXISTS offer_draws_shop_idx ON offer_draws(shop_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS offer_draws_one_open_idx ON offer_draws(shop_id) WHERE status = 'open';

CREATE TABLE IF NOT EXISTS offer_draw_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    draw_id UUID NOT NULL REFERENCES offer_draws(id) ON DELETE CASCADE,
    bill_no VARCHAR(24) NOT NULL,
    mobile CHAR(10) NOT NULL CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    disqualified BOOLEAN NOT NULL DEFAULT false,
    consent_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_draw_entries_bill_key UNIQUE (draw_id, bill_no)
);
CREATE INDEX IF NOT EXISTS offer_draw_entries_mobile_idx ON offer_draw_entries(draw_id, mobile);

ALTER TABLE offer_draws ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_draw_entries ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_draws, offer_draw_entries FROM anon, authenticated;
GRANT ALL ON offer_draws, offer_draw_entries TO service_role;
