-- RightOffers app notifications (migration 046). Phones subscribe to Firebase topics "everyone" and "area-<first 3 PIN
-- digits>", so no device tokens or locations are stored. One row per India date once the daily summary was sent.
CREATE TABLE push_digest_runs (
    run_date DATE PRIMARY KEY,
    districts INTEGER NOT NULL DEFAULT 0,
    offers INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE push_digest_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON push_digest_runs FROM anon, authenticated;
GRANT ALL ON push_digest_runs TO service_role;
