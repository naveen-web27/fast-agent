-- Thirumana Thagaval Maiyam: expiring customer shortlist links. A broker shares one master link per shortlist;
-- each profile in it also gets a link (derived from the master token hash) for WhatsApp. Admin-only tables.
-- Run on dev first, then production, before deploying the matching backend.
CREATE TABLE IF NOT EXISTS matrimony_shares (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    anchor_profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    -- SHA-256 of the master token; the token itself is shown once and never stored.
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    -- NULL means unlimited page loads.
    view_limit INTEGER CHECK (view_limit IS NULL OR view_limit > 0),
    view_count INTEGER NOT NULL DEFAULT 0,
    last_viewed_at TIMESTAMPTZ,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS matrimony_share_items (
    share_id UUID NOT NULL REFERENCES matrimony_shares(id) ON DELETE CASCADE,
    profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (share_id, profile_id)
);

CREATE INDEX IF NOT EXISTS matrimony_shares_anchor_idx ON matrimony_shares(anchor_profile_id, created_at DESC);
CREATE INDEX IF NOT EXISTS matrimony_share_items_profile_idx ON matrimony_share_items(profile_id);

ALTER TABLE matrimony_shares ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_share_items ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON matrimony_shares, matrimony_share_items FROM anon, authenticated;
GRANT ALL ON matrimony_shares, matrimony_share_items TO service_role;
