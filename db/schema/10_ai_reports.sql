-- RightConnect schema · Tamil AI reports & Porutham
-- AI reports, family members, usage and the Porutham history / packs.
-- Edit this file together with every migration that changes these tables, then run
--   python3 db/scripts/build_schema.py
-- to rebuild db/schema.sql (the single file used for a fresh database).

CREATE TABLE ai_reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    service_type varchar(40) NOT NULL,
    user_inputs jsonb NOT NULL DEFAULT '{}'::jsonb,
    calculated_data jsonb,
    ai_report text,
    variants jsonb NOT NULL DEFAULT '{}'::jsonb,
    status varchar(16) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed', 'failed')),
    language varchar(2) NOT NULL DEFAULT 'ta' CHECK (language IN ('ta', 'en')),
    user_id uuid REFERENCES users(id) ON DELETE CASCADE,
    token_hash char(64) NOT NULL CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    tier varchar(16) NOT NULL DEFAULT 'basic' CHECK (tier = 'basic'),
    engine_version varchar(40) NOT NULL DEFAULT '1.0.0',
    prompt_version varchar(40) NOT NULL DEFAULT '1.0.0',
    attempt_count integer NOT NULL DEFAULT 1 CHECK (attempt_count BETWEEN 1 AND 5),
    generation_attempt integer NOT NULL DEFAULT 1 CHECK (generation_attempt = attempt_count),
    error_code varchar(40),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    last_attempt_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_ai_reports_user_created ON ai_reports(user_id, created_at DESC);
CREATE INDEX ix_ai_reports_created ON ai_reports(created_at);
CREATE INDEX ix_ai_reports_pending ON ai_reports(last_attempt_at) WHERE status = 'pending';

CREATE TABLE ai_report_family_members (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label varchar(80) NOT NULL CHECK (char_length(label) BETWEEN 1 AND 80),
    details jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_ai_report_family_user ON ai_report_family_members(user_id);

CREATE TABLE ai_report_usage (
    id varchar(160) PRIMARY KEY,
    count integer NOT NULL DEFAULT 0 CHECK (count >= 0),
    expires_at timestamptz NOT NULL
);
CREATE INDEX ix_ai_report_usage_expires ON ai_report_usage(expires_at);
REVOKE ALL ON ai_reports, ai_report_family_members, ai_report_usage FROM anon, authenticated;
GRANT ALL ON ai_reports, ai_report_family_members, ai_report_usage TO service_role;

CREATE TABLE porutham_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id uuid NOT NULL,
    kind varchar(10) NOT NULL DEFAULT 'kattam' CHECK (kind IN ('kattam', 'jathagam')),
    couple_key char(48) NOT NULL,
    bride_name varchar(100) NOT NULL DEFAULT '',
    groom_name varchar(100) NOT NULL DEFAULT '',
    inputs jsonb NOT NULL,
    level varchar(6) NOT NULL CHECK (level IN ('high', 'medium', 'low')),
    stars_matched smallint NOT NULL,
    kattam_matched smallint NOT NULL,
    unlocked boolean NOT NULL DEFAULT false,
    report_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (auth_user_id, couple_key)
);
CREATE INDEX ix_porutham_history_owner ON porutham_history(auth_user_id, updated_at);

CREATE TABLE porutham_packs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id uuid NOT NULL,
    razorpay_order_id text UNIQUE,
    razorpay_payment_id text UNIQUE,
    amount_paise integer NOT NULL CHECK (amount_paise >= 100),
    reports_total integer NOT NULL CHECK (reports_total > 0),
    reports_used integer NOT NULL DEFAULT 0 CHECK (reports_used BETWEEN 0 AND reports_total),
    days integer NOT NULL CHECK (days > 0),
    status varchar(8) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid')),
    paid_at timestamptz,
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_porutham_packs_owner ON porutham_packs(auth_user_id, status, expires_at);
REVOKE ALL ON porutham_history, porutham_packs FROM anon, authenticated;
GRANT ALL ON porutham_history, porutham_packs TO service_role;
