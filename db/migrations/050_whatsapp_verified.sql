-- WhatsApp-verified mobiles in Namma Ooru Offers (WhatsApp sign-in, Supabase Send SMS hook).
-- * offer_shops.phone_verified_at: set while the shop's phone or WhatsApp number is its owner's WhatsApp-verified
--   mobile ("✅ Verified shop" badge); cleared when that number changes. Free offers need it once WhatsApp sign-in is on.
-- * offer_redemptions: customers can now get a 6-digit claim code with their verified mobile ("first N customers");
--   the owner enters the code to confirm. auth_user_id = the customer's account (one per offer), code = their code,
--   confirmed_at = when the owner confirmed it (NULL = code not used yet; only confirmed rows count). Rows the owner
--   typed in by mobile were confirmed when added.
-- Run on dev first, then production, after 049 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offer_shops ADD COLUMN IF NOT EXISTS phone_verified_at TIMESTAMPTZ;

ALTER TABLE offer_redemptions ADD COLUMN IF NOT EXISTS auth_user_id UUID;
ALTER TABLE offer_redemptions ADD COLUMN IF NOT EXISTS code CHAR(6);
ALTER TABLE offer_redemptions ADD COLUMN IF NOT EXISTS confirmed_at TIMESTAMPTZ;
UPDATE offer_redemptions SET confirmed_at = created_at WHERE confirmed_at IS NULL AND code IS NULL;
DO $$ BEGIN
    ALTER TABLE offer_redemptions ADD CONSTRAINT offer_redemptions_code_check CHECK (code IS NULL OR code ~ '^[0-9]{6}$');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
DO $$ BEGIN
    ALTER TABLE offer_redemptions ADD CONSTRAINT offer_redemptions_confirmed_check CHECK (code IS NOT NULL OR confirmed_at IS NOT NULL);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS offer_redemptions_code_key ON offer_redemptions(offer_id, code) WHERE code IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS offer_redemptions_user_key ON offer_redemptions(offer_id, auth_user_id) WHERE auth_user_id IS NOT NULL;
