-- RightOffers WhatsApp chatbot (migration 054): contacts with their area and offer-message consent; handled message ids.
CREATE TABLE whatsapp_contacts (
    mobile CHAR(10) PRIMARY KEY CONSTRAINT whatsapp_contacts_mobile_check CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    pincode CHAR(6) CONSTRAINT whatsapp_contacts_pincode_check CHECK (pincode IS NULL OR pincode ~ '^[1-9][0-9]{5}$'),
    opted_in_at TIMESTAMPTZ,
    opted_out_at TIMESTAMPTZ,
    -- Last weekly offer message (migration 055): at most one every 6 days.
    last_marketing_at TIMESTAMPTZ,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX whatsapp_contacts_optin_idx ON whatsapp_contacts(pincode) WHERE opted_in_at IS NOT NULL AND opted_out_at IS NULL;

CREATE TABLE whatsapp_inbound (
    message_id VARCHAR(128) PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX whatsapp_inbound_received_idx ON whatsapp_inbound(received_at);

-- Weekly offer messages sent from the admin "📣 Marketing" screen (migration 055).
CREATE TABLE marketing_campaigns (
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
CREATE INDEX marketing_campaigns_created_idx ON marketing_campaigns(created_at DESC);

ALTER TABLE whatsapp_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE whatsapp_inbound ENABLE ROW LEVEL SECURITY;
ALTER TABLE marketing_campaigns ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON whatsapp_contacts, whatsapp_inbound, marketing_campaigns FROM anon, authenticated;
GRANT ALL ON whatsapp_contacts, whatsapp_inbound, marketing_campaigns TO service_role;
