-- RightOffers app notifications (Firebase Cloud Messaging topics). Phones subscribe in the app to "everyone" and to
-- their postal district ("area-636" = PIN codes 636xxx), so no device tokens or locations are stored here.
-- * push_digest_runs: one row per India date once the daily "new offers near you" summary was sent, so restarts or a
--   second server never send it twice.
-- Run on dev first, then production, before deploying the matching backend. Safe to run twice.
CREATE TABLE IF NOT EXISTS push_digest_runs (
    run_date DATE PRIMARY KEY,
    districts INTEGER NOT NULL DEFAULT 0,
    offers INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE push_digest_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON push_digest_runs FROM anon, authenticated;
GRANT ALL ON push_digest_runs TO service_role;
