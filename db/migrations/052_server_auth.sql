-- RightConnect's own sign-in (WhatsApp codes made, sent and checked by the API; no Supabase Auth dependency).
-- * auth_logins: how an account signs in. provider 'whatsapp' + subject = 10-digit mobile (verified by a code);
--   'google' is reserved for moving Google sign-in here later. auth_user_id is the same id every table already uses
--   (Google users keep their Supabase id; WhatsApp-only users get a new one). One mobile per account and per number.
-- * auth_codes: 6-digit codes, stored only as an HMAC hash; 10 minutes, 5 tries. Deleted after 2 days.
-- * auth_sessions: one row per signed-in device; the refresh token is stored only as a SHA-256 hash and rotated on use.
-- Run on dev first, then production, after 051 and before deploying the matching backend. Safe to run twice.
CREATE TABLE IF NOT EXISTS auth_logins (
    provider VARCHAR(16) NOT NULL CONSTRAINT auth_logins_provider_check CHECK (provider IN ('whatsapp', 'google')),
    subject VARCHAR(254) NOT NULL,
    auth_user_id UUID NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, subject),
    CONSTRAINT auth_logins_user_provider_key UNIQUE (auth_user_id, provider)
);

CREATE TABLE IF NOT EXISTS auth_codes (
    id UUID PRIMARY KEY,
    mobile CHAR(10) NOT NULL CONSTRAINT auth_codes_mobile_check CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    purpose VARCHAR(8) NOT NULL CONSTRAINT auth_codes_purpose_check CHECK (purpose IN ('login', 'verify')),
    auth_user_id UUID,
    code_hash CHAR(64) NOT NULL,
    tries SMALLINT NOT NULL DEFAULT 0,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS auth_codes_mobile_idx ON auth_codes(mobile, created_at DESC);
CREATE INDEX IF NOT EXISTS auth_codes_created_idx ON auth_codes(created_at);

CREATE TABLE IF NOT EXISTS auth_sessions (
    id UUID PRIMARY KEY,
    auth_user_id UUID NOT NULL,
    refresh_hash CHAR(64) NOT NULL CONSTRAINT auth_sessions_refresh_key UNIQUE,
    previous_hash CHAR(64),
    rotated_at TIMESTAMPTZ,
    user_agent VARCHAR(160) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(auth_user_id);
CREATE INDEX IF NOT EXISTS auth_sessions_previous_idx ON auth_sessions(previous_hash) WHERE previous_hash IS NOT NULL;

ALTER TABLE auth_logins ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON auth_logins, auth_codes, auth_sessions FROM anon, authenticated;
GRANT ALL ON auth_logins, auth_codes, auth_sessions TO service_role;

-- One-time copy (Supabase databases only): numbers that Supabase's phone sign-in already verified keep their account.
-- Does nothing on other databases or when there are none.
DO $$ BEGIN
    IF to_regclass('auth.users') IS NOT NULL THEN
        INSERT INTO auth_logins (provider, subject, auth_user_id, verified_at)
        SELECT DISTINCT ON (right(u.phone, 10)) 'whatsapp', right(u.phone, 10), u.id, u.phone_confirmed_at
        FROM auth.users u
        WHERE u.phone_confirmed_at IS NOT NULL AND u.phone ~ '^\+?91[6-9][0-9]{9}$'
          AND NOT EXISTS (SELECT 1 FROM auth_logins l WHERE l.auth_user_id = u.id AND l.provider = 'whatsapp')
        ORDER BY right(u.phone, 10), u.phone_confirmed_at
        ON CONFLICT DO NOTHING;
    END IF;
END $$;
