-- RightOffers weekly offer messages on WhatsApp (admin "📣 Marketing" screen). Sending stays off until Meta business
-- verification and an approved Marketing template (WHATSAPP_MARKETING_TEMPLATE).
-- * whatsapp_contacts.last_marketing_at: when this number last got an offer message (at most one every 6 days).
-- * marketing_campaigns: each send from the admin screen: area (postal district, NULL = all), how many people were
--   due, sent, skipped (no new offers in their area) and failed.
-- Run on dev first, then production, after 054 and before deploying the matching backend. Safe to run twice.
ALTER TABLE whatsapp_contacts ADD COLUMN IF NOT EXISTS last_marketing_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS marketing_campaigns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    area VARCHAR(3) CONSTRAINT marketing_campaigns_area_check CHECK (area IS NULL OR area ~ '^[1-9][0-9]{2}$'),
    template VARCHAR(512) NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'sending' CONSTRAINT marketing_campaigns_status_check CHECK (status IN ('sending', 'done', 'failed')),
    audience INTEGER NOT NULL DEFAULT 0,
    sent INTEGER NOT NULL DEFAULT 0,
    skipped INTEGER NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,
    created_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS marketing_campaigns_created_idx ON marketing_campaigns(created_at DESC);
ALTER TABLE marketing_campaigns ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON marketing_campaigns FROM anon, authenticated;
GRANT ALL ON marketing_campaigns TO service_role;
