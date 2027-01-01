-- RightConnect's own sign-in (migration 052): WhatsApp codes and sessions issued by the API, not Supabase Auth.
CREATE TABLE auth_logins (
    provider VARCHAR(16) NOT NULL CONSTRAINT auth_logins_provider_check CHECK (provider IN ('whatsapp', 'google')),
    subject VARCHAR(254) NOT NULL,
    auth_user_id UUID NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, subject),
    CONSTRAINT auth_logins_user_provider_key UNIQUE (auth_user_id, provider)
);

CREATE TABLE auth_codes (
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
CREATE INDEX auth_codes_mobile_idx ON auth_codes(mobile, created_at DESC);
CREATE INDEX auth_codes_created_idx ON auth_codes(created_at);

CREATE TABLE auth_sessions (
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
CREATE INDEX auth_sessions_user_idx ON auth_sessions(auth_user_id);
CREATE INDEX auth_sessions_previous_idx ON auth_sessions(previous_hash) WHERE previous_hash IS NOT NULL;

ALTER TABLE auth_logins ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON auth_logins, auth_codes, auth_sessions FROM anon, authenticated;
GRANT ALL ON auth_logins, auth_codes, auth_sessions TO service_role;
