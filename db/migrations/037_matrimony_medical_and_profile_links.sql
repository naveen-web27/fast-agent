-- Thirumana Thagaval Maiyam: opaque per-profile share links and the pre-marriage medical check.
-- Run on dev first, then production, before deploying the matching backend. Safe to run twice.

-- Each profile inside a shortlist gets its own random link code (?p=...), so links never show TM numbers or IDs.
ALTER TABLE matrimony_share_items ADD COLUMN IF NOT EXISTS ref TEXT;
UPDATE matrimony_share_items SET ref = replace(gen_random_uuid()::text, '-', '') WHERE ref IS NULL;
ALTER TABLE matrimony_share_items ALTER COLUMN ref SET NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS matrimony_share_items_ref_key ON matrimony_share_items(ref);

-- Medical check. Results map a test key (hiv, hbsag, ...) to 'normal' or 'abnormal'; a missing key means not done.
-- Results and blood group appear on customer links and the PDF; medical_notes and report files stay with the bureau.
ALTER TABLE matrimony_profiles
    ADD COLUMN IF NOT EXISTS medical_check_pref TEXT
        CHECK (medical_check_pref IS NULL OR medical_check_pref IN ('required', 'preferred', 'not_needed')),
    ADD COLUMN IF NOT EXISTS blood_group TEXT
        CHECK (blood_group IS NULL OR blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    ADD COLUMN IF NOT EXISTS medical_tested_on DATE,
    ADD COLUMN IF NOT EXISTS medical_lab TEXT,
    ADD COLUMN IF NOT EXISTS medical_results JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(medical_results) = 'object'),
    ADD COLUMN IF NOT EXISTS medical_notes TEXT;

-- Medical report files (PDF/JPG/PNG, ≤1 MB each). Broker-only: never served on customer links.
CREATE TABLE IF NOT EXISTS matrimony_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'medical_report' CHECK (kind IN ('medical_report')),
    file_name TEXT NOT NULL,
    content_type TEXT NOT NULL CHECK (content_type IN ('application/pdf', 'image/jpeg', 'image/png')),
    data BYTEA NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS matrimony_documents_profile_idx ON matrimony_documents(profile_id, created_at);

ALTER TABLE matrimony_documents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON matrimony_documents FROM anon, authenticated;
GRANT ALL ON matrimony_documents TO service_role;
