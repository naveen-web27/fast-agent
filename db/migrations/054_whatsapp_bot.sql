-- RightOffers WhatsApp chatbot (the webhook on the RightOffers number; replies are free within 24 hours).
-- * whatsapp_contacts: people who messaged the bot: their last chosen PIN code (so "biryani" searches near them) and
--   consent for offer messages ("send me offers" -> opted_in_at; "STOP" -> opted_out_at). Marketing messages go only
--   to opted-in numbers, after Meta business verification. Idle numbers without consent are deleted after 180 days.
-- * whatsapp_inbound: ids of handled messages, so a webhook Meta sends twice is answered once. Kept 7 days.
-- Run on dev first, then production, after 053 and before deploying the matching backend. Safe to run twice.
CREATE TABLE IF NOT EXISTS whatsapp_contacts (
    mobile CHAR(10) PRIMARY KEY CONSTRAINT whatsapp_contacts_mobile_check CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    pincode CHAR(6) CONSTRAINT whatsapp_contacts_pincode_check CHECK (pincode IS NULL OR pincode ~ '^[1-9][0-9]{5}$'),
    opted_in_at TIMESTAMPTZ,
    opted_out_at TIMESTAMPTZ,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS whatsapp_contacts_optin_idx ON whatsapp_contacts(pincode) WHERE opted_in_at IS NOT NULL AND opted_out_at IS NULL;

CREATE TABLE IF NOT EXISTS whatsapp_inbound (
    message_id VARCHAR(128) PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS whatsapp_inbound_received_idx ON whatsapp_inbound(received_at);

ALTER TABLE whatsapp_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE whatsapp_inbound ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON whatsapp_contacts, whatsapp_inbound FROM anon, authenticated;
GRANT ALL ON whatsapp_contacts, whatsapp_inbound TO service_role;
