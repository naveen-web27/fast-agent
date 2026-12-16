-- RightConnect initial PostgreSQL schema.
-- Run this in the Supabase SQL Editor or against a Neon database.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE user_role AS ENUM ('customer', 'expert', 'company_admin', 'platform_admin', 'worker');
CREATE TYPE profile_kind AS ENUM ('expert', 'company');
CREATE TYPE request_status AS ENUM ('submitted', 'accepted', 'meeting_booked', 'provider_invited', 'completed', 'cancelled');
CREATE TYPE verification_status AS ENUM ('pending', 'verified', 'rejected');
CREATE TYPE subscription_tier AS ENUM ('free', 'pro', 'enterprise');

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id UUID NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    role user_role NOT NULL DEFAULT 'customer',
    interests TEXT[] NOT NULL DEFAULT '{}',
    looking_for_help BOOLEAN NOT NULL DEFAULT TRUE,
    need_fulfilled_at TIMESTAMPTZ,
    bio TEXT,
    city TEXT,
    pincode TEXT CONSTRAINT users_pincode_check CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    locality TEXT,
    avatar_url TEXT,
    subscription_tier subscription_tier NOT NULL DEFAULT 'free',
    subscription_expires_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    blocked_at TIMESTAMPTZ,
    blocked_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_auth_user_id_active_idx ON users(auth_user_id) WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX users_email_active_idx ON users(email) WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX users_phone_active_idx ON users(phone) WHERE deleted_at IS NULL AND phone IS NOT NULL;

CREATE TABLE payments (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan TEXT NOT NULL CHECK (plan IN ('pro', 'enterprise')),
    amount_paise INTEGER NOT NULL CHECK (amount_paise >= 100),
    razorpay_link_id TEXT UNIQUE,
    razorpay_order_id TEXT UNIQUE,
    razorpay_payment_id TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'refunded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_at TIMESTAMPTZ,
    access_expires_at TIMESTAMPTZ
);
CREATE INDEX payments_user_id_idx ON payments(user_id);

CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT,
    website_url TEXT,
    city TEXT,
    verification verification_status NOT NULL DEFAULT 'pending',
    email_domain_verified BOOLEAN NOT NULL DEFAULT FALSE,
    subscription_tier subscription_tier NOT NULL DEFAULT 'free',
    subscription_expires_at TIMESTAMPTZ,
    -- 'unclaimed' listings are added by a platform admin until the real owner claims them.
    claim_status TEXT NOT NULL DEFAULT 'claimed' CONSTRAINT organizations_claim_status_check CHECK (claim_status IN ('unclaimed', 'claimed')),
    contact_email TEXT,
    contact_phone TEXT,
    claimed_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE organization_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    member_role TEXT NOT NULL DEFAULT 'admin' CHECK (member_role IN ('admin', 'staff')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, user_id)
);

CREATE TABLE email_verifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'company_domain',
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    attempts SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX email_verifications_email_idx ON email_verifications(email, purpose);

CREATE TABLE profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    kind profile_kind NOT NULL,
    display_name TEXT NOT NULL,
    headline TEXT NOT NULL,
    bio TEXT,
    city TEXT,
    pincode TEXT CONSTRAINT profiles_pincode_check CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    locality TEXT,
    years_experience SMALLINT,
    languages TEXT[] NOT NULL DEFAULT '{}',
    keywords TEXT[] NOT NULL DEFAULT '{}',
    avatar_url TEXT,
    verification verification_status NOT NULL DEFAULT 'pending',
    average_rating NUMERIC(2,1) NOT NULL DEFAULT 0,
    review_count INTEGER NOT NULL DEFAULT 0,
    response_minutes INTEGER,
    show_resolved_count BOOLEAN NOT NULL DEFAULT TRUE,
    -- "View contact" (migration 031): blank phone/email fall back to the owner's account (or company admin's).
    contact_phone TEXT,
    contact_email TEXT,
    show_contact BOOLEAN NOT NULL DEFAULT TRUE,
    subscription_tier subscription_tier NOT NULL DEFAULT 'free',
    subscription_expires_at TIMESTAMPTZ,
    intro_video_url TEXT,
    portfolio_url TEXT,
    founded_year SMALLINT CHECK (founded_year BETWEEN 1800 AND 2100),
    team_size TEXT,
    view_count INTEGER NOT NULL DEFAULT 0,
    blocked_at TIMESTAMPTZ,
    blocked_reason TEXT,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((kind = 'expert' AND user_id IS NOT NULL) OR (kind = 'company' AND organization_id IS NOT NULL))
);

CREATE UNIQUE INDEX profiles_user_expert_unique_idx ON profiles(user_id) WHERE kind = 'expert' AND deleted_at IS NULL;

CREATE TABLE services (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE profile_services (
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
    PRIMARY KEY (profile_id, service_id)
);

CREATE TABLE credentials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    issuing_body TEXT,
    credential_number TEXT,
    document_url TEXT,
    verification verification_status NOT NULL DEFAULT 'pending',
    verified_at TIMESTAMPTZ
);

CREATE TABLE social_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    url TEXT NOT NULL,
    follower_count INTEGER,
    UNIQUE (profile_id, platform)
);

CREATE TABLE requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES users(id),
    service_id UUID REFERENCES services(id),
    title TEXT NOT NULL,
    requirements TEXT NOT NULL,
    city TEXT,
    status request_status NOT NULL DEFAULT 'submitted',
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE request_participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    participant_role TEXT NOT NULL CHECK (participant_role IN ('customer', 'expert', 'company')),
    accepted_at TIMESTAMPTZ,
    completion_confirmed_at TIMESTAMPTZ,
    completion_disputed_at TIMESTAMPTZ,
    assigned_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    CHECK (user_id IS NOT NULL OR organization_id IS NOT NULL)
);

CREATE TABLE request_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    author_id UUID REFERENCES users(id),
    event_type TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    meeting_url TEXT,
    status TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'confirmed', 'cancelled', 'completed')),
    profile_id UUID REFERENCES profiles(id) ON DELETE CASCADE,
    booked_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE UNIQUE INDEX appointments_profile_slot_active_idx
    ON appointments(profile_id, starts_at)
    WHERE status IN ('proposed', 'confirmed');

CREATE TABLE availability_slots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    weekday SMALLINT NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    CHECK (end_time > start_time)
);
CREATE INDEX availability_slots_profile_idx ON availability_slots(profile_id);

CREATE TABLE profile_offerings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT,
    price_min_inr INTEGER CHECK (price_min_inr >= 0),
    price_max_inr INTEGER CHECK (price_max_inr >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (price_max_inr IS NULL OR price_min_inr IS NULL OR price_max_inr >= price_min_inr)
);
CREATE INDEX profile_offerings_profile_idx ON profile_offerings(profile_id);

CREATE TABLE profile_experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    organization TEXT NOT NULL,
    location TEXT,
    start_date DATE NOT NULL,
    end_date DATE,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_date IS NULL OR end_date >= start_date)
);
CREATE INDEX profile_experiences_profile_idx ON profile_experiences(profile_id);

CREATE TABLE profile_educations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    school TEXT NOT NULL,
    degree TEXT,
    field_of_study TEXT,
    start_year SMALLINT CHECK (start_year BETWEEN 1900 AND 2100),
    end_year SMALLINT CHECK (end_year BETWEEN 1900 AND 2100),
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_year IS NULL OR start_year IS NULL OR end_year >= start_year)
);
CREATE INDEX profile_educations_profile_idx ON profile_educations(profile_id);

CREATE TABLE organization_invites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    invited_by UUID REFERENCES users(id) ON DELETE SET NULL,
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX organization_invites_pending_idx
    ON organization_invites(organization_id, lower(email))
    WHERE accepted_at IS NULL;

CREATE TABLE reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES requests(id),
    reviewer_id UUID NOT NULL REFERENCES users(id),
    profile_id UUID NOT NULL REFERENCES profiles(id),
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT NOT NULL,
    verified_interaction BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (request_id, reviewer_id, profile_id)
);

CREATE TABLE saved_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, profile_id)
);

CREATE TABLE admin_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    admin_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('user', 'profile', 'request', 'organization', 'worker')),
    target_id UUID NOT NULL,
    target_label TEXT,
    reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX admin_actions_created_idx ON admin_actions(created_at DESC);

CREATE INDEX profiles_kind_verification_idx ON profiles(kind, verification);
CREATE INDEX profiles_city_idx ON profiles(city);
CREATE INDEX profiles_pincode_idx ON profiles(pincode) WHERE deleted_at IS NULL;
CREATE INDEX requests_customer_status_idx ON requests(customer_id, status);
CREATE INDEX request_events_request_created_idx ON request_events(request_id, created_at DESC);
CREATE UNIQUE INDEX request_participants_user_unique_idx
    ON request_participants(request_id, participant_role, user_id)
    WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX request_participants_organization_unique_idx
    ON request_participants(request_id, participant_role, organization_id)
    WHERE organization_id IS NOT NULL;

-- payments is created before profiles/organizations, so its identity links are added here.
ALTER TABLE payments ADD COLUMN profile_id UUID REFERENCES profiles(id) ON DELETE SET NULL;
ALTER TABLE payments ADD COLUMN organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL;

CREATE INDEX saved_profiles_user_idx ON saved_profiles(user_id, created_at DESC);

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

CREATE TABLE video_showcases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    source_url VARCHAR(500) NOT NULL,
    title VARCHAR(120) NOT NULL CHECK (char_length(btrim(title)) BETWEEN 2 AND 120),
    description VARCHAR(600) NOT NULL CHECK (char_length(btrim(description)) BETWEEN 2 AND 600),
    cover_url VARCHAR(1000) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT video_showcases_profile_source_key UNIQUE (profile_id, source_url)
);
CREATE INDEX ix_video_showcases_profile_id ON video_showcases(profile_id);
CREATE INDEX video_showcases_created_idx ON video_showcases(created_at, id);
REVOKE ALL ON video_showcases FROM anon, authenticated;
GRANT ALL ON video_showcases TO service_role;

CREATE TABLE organization_claims (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    business_email TEXT NOT NULL,
    email_matches_listing BOOLEAN NOT NULL DEFAULT FALSE,
    phone TEXT,
    note TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    review_reason TEXT,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX organization_claims_one_pending_idx ON organization_claims(organization_id, user_id) WHERE status = 'pending';
CREATE INDEX organization_claims_status_idx ON organization_claims(status, created_at);
REVOKE ALL ON organization_claims FROM anon, authenticated;
GRANT ALL ON organization_claims TO service_role;

-- Local workforce hub (migration 024).
CREATE TABLE worker_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    headline TEXT NOT NULL,
    bio TEXT,
    city TEXT,
    area TEXT,
    pincode TEXT CONSTRAINT worker_profiles_pincode_check CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    languages TEXT[] NOT NULL DEFAULT '{}',
    years_experience SMALLINT CHECK (years_experience BETWEEN 0 AND 70),
    skills TEXT[] NOT NULL DEFAULT '{}',
    rate_amount INTEGER CHECK (rate_amount >= 0),
    -- Pay range: rate_amount is the lower end, rate_max the optional upper end; rate_hidden keeps it private.
    rate_max INTEGER,
    rate_hidden BOOLEAN NOT NULL DEFAULT FALSE,
    -- Signed-in users may call/WhatsApp the worker directly (contact_phone, else the account phone).
    show_contact BOOLEAN NOT NULL DEFAULT FALSE,
    rate_unit TEXT CHECK (rate_unit IN ('hour', 'day', 'month')),
    -- Migration 031: how and where the worker wants to work.
    work_mode TEXT CONSTRAINT worker_profiles_work_mode_check CHECK (work_mode IS NULL OR work_mode IN ('onsite', 'remote', 'hybrid')),
    preferred_location TEXT,
    availability TEXT NOT NULL DEFAULT 'available' CHECK (availability IN ('available', 'busy', 'offline')),
    busy_until DATE,
    availability_updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    contact_phone TEXT,
    -- Email shown with the phone on "View contact" (admin-collected; self-signed workers use their account email).
    contact_email TEXT,
    avatar_url TEXT,
    claim_status TEXT NOT NULL DEFAULT 'claimed' CHECK (claim_status IN ('unclaimed', 'claimed')),
    claim_code_hash TEXT,
    claim_code_expires_at TIMESTAMPTZ,
    -- Personal worker link (hash only) for workers who can't use Google/email sign-in.
    access_key_hash TEXT,
    access_key_created_at TIMESTAMPTZ,
    claimed_at TIMESTAMPTZ,
    adult_confirmed_at TIMESTAMPTZ,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    average_rating NUMERIC(2, 1) NOT NULL DEFAULT 0,
    review_count INTEGER NOT NULL DEFAULT 0,
    blocked_at TIMESTAMPTZ,
    blocked_reason TEXT,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT worker_profiles_rate_range_check CHECK (rate_max IS NULL OR (rate_amount IS NOT NULL AND rate_max >= rate_amount))
);
CREATE UNIQUE INDEX worker_profiles_user_active_idx ON worker_profiles(user_id) WHERE user_id IS NOT NULL AND deleted_at IS NULL;
CREATE UNIQUE INDEX worker_profiles_access_key_idx ON worker_profiles(access_key_hash) WHERE access_key_hash IS NOT NULL;
CREATE UNIQUE INDEX worker_profiles_claim_code_idx ON worker_profiles(claim_code_hash) WHERE claim_code_hash IS NOT NULL;
CREATE INDEX worker_profiles_search_idx ON worker_profiles(city, availability) WHERE deleted_at IS NULL AND blocked_at IS NULL;
CREATE INDEX worker_profiles_pincode_idx ON worker_profiles(pincode) WHERE deleted_at IS NULL;

CREATE TABLE job_posts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    poster_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    skill TEXT NOT NULL,
    city TEXT NOT NULL,
    area TEXT,
    pincode TEXT CONSTRAINT job_posts_pincode_check CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    openings SMALLINT NOT NULL DEFAULT 1 CHECK (openings BETWEEN 1 AND 500),
    pay TEXT,
    starts_on DATE,
    description TEXT,
    contact_phone TEXT,
    show_contact BOOLEAN NOT NULL DEFAULT FALSE,
    work_mode TEXT NOT NULL DEFAULT 'onsite' CONSTRAINT job_posts_work_mode_check CHECK (work_mode IN ('onsite', 'remote', 'hybrid')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    closed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX job_posts_open_idx ON job_posts(status, created_at DESC);
CREATE INDEX job_posts_poster_idx ON job_posts(poster_user_id);
CREATE INDEX job_posts_pincode_idx ON job_posts(pincode) WHERE status = 'open';

CREATE TABLE worker_hires (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    worker_id UUID NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    employer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    job_id UUID REFERENCES job_posts(id) ON DELETE SET NULL,
    initiated_by TEXT NOT NULL CHECK (initiated_by IN ('employer', 'worker')),
    title TEXT NOT NULL,
    details TEXT,
    location TEXT,
    start_date DATE,
    pay_offer TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'declined', 'cancelled', 'completed')),
    responded_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX worker_hires_worker_idx ON worker_hires(worker_id, created_at DESC);
CREATE INDEX worker_hires_employer_idx ON worker_hires(employer_user_id, created_at DESC);
CREATE UNIQUE INDEX worker_hires_one_open_request_idx ON worker_hires(worker_id, employer_user_id) WHERE status = 'pending' AND job_id IS NULL;
CREATE UNIQUE INDEX worker_hires_one_application_idx ON worker_hires(worker_id, job_id) WHERE job_id IS NOT NULL AND status IN ('pending', 'accepted');

CREATE TABLE worker_experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    worker_id UUID NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    employer_name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    start_date DATE,
    end_date DATE,
    description TEXT,
    skills TEXT[] NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'self' CHECK (status IN ('self', 'pending', 'verified', 'declined')),
    added_by TEXT NOT NULL DEFAULT 'worker' CHECK (added_by IN ('worker', 'employer')),
    verified_by UUID REFERENCES users(id) ON DELETE SET NULL,
    verified_at TIMESTAMPTZ,
    hire_id UUID REFERENCES worker_hires(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);
CREATE INDEX worker_experiences_worker_idx ON worker_experiences(worker_id);
CREATE INDEX worker_experiences_pending_idx ON worker_experiences(organization_id) WHERE status = 'pending';

CREATE TABLE worker_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hire_id UUID NOT NULL UNIQUE REFERENCES worker_hires(id) ON DELETE CASCADE,
    worker_id UUID NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    reviewer_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX worker_reviews_worker_idx ON worker_reviews(worker_id, created_at DESC);

-- Who viewed a worker's phone/email (migration 030): one row per (worker, viewer); new rows count toward the
-- viewer's daily contact limit. Workers can report a caller; admins review the reports.
CREATE TABLE worker_contact_views (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    worker_id UUID NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    viewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    first_viewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_viewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    view_count INTEGER NOT NULL DEFAULT 1,
    reported_at TIMESTAMPTZ,
    report_reason TEXT,
    CONSTRAINT worker_contact_views_once UNIQUE (worker_id, viewer_user_id)
);
CREATE INDEX worker_contact_views_viewer_idx ON worker_contact_views(viewer_user_id, first_viewed_at DESC);
CREATE INDEX worker_contact_views_reported_idx ON worker_contact_views(reported_at DESC) WHERE reported_at IS NOT NULL;

-- Who viewed an expert's/company's contact (migration 031); shares the viewer's daily limit with worker_contact_views.
CREATE TABLE profile_contact_views (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    viewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    first_viewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_viewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    view_count INTEGER NOT NULL DEFAULT 1,
    CONSTRAINT profile_contact_views_once UNIQUE (profile_id, viewer_user_id)
);
CREATE INDEX profile_contact_views_viewer_idx ON profile_contact_views(viewer_user_id, first_viewed_at DESC);
CREATE INDEX profile_contact_views_profile_idx ON profile_contact_views(profile_id, last_viewed_at DESC);

REVOKE ALL ON worker_profiles, job_posts, worker_hires, worker_experiences, worker_reviews, worker_contact_views, profile_contact_views FROM anon, authenticated;
GRANT ALL ON worker_profiles, job_posts, worker_hires, worker_experiences, worker_reviews, worker_contact_views, profile_contact_views TO service_role;

-- Leads (migration 032): enquiries (e.g. WhatsApp from ads) tracked by admins until they sign up.
CREATE TABLE leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name TEXT,
    phone TEXT NOT NULL,
    lead_type TEXT NOT NULL DEFAULT 'unknown' CHECK (lead_type IN ('unknown', 'customer', 'expert', 'company', 'worker')),
    business_name TEXT,
    service TEXT,
    city TEXT,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'contacted', 'interested', 'follow_up', 'not_interested', 'signed_up')),
    follow_up_on DATE,
    notes TEXT,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX leads_phone_idx ON leads(phone);
CREATE INDEX leads_status_idx ON leads(status, follow_up_on);
CREATE INDEX leads_created_idx ON leads(created_at DESC);
REVOKE ALL ON leads FROM anon, authenticated;
GRANT ALL ON leads TO service_role;

-- RightConnect Marketing leads (migration 033): agency clients for posters/ads, with follow-ups, payments and feedback.
CREATE TABLE marketing_leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name TEXT,
    phone TEXT NOT NULL,
    business_name TEXT,
    business_type TEXT,
    city TEXT,
    service TEXT,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'called', 'interested', 'converted', 'in_progress', 'completed', 'lost')),
    deal_amount INTEGER CHECK (deal_amount IS NULL OR deal_amount >= 0),
    follow_up_on DATE,
    next_action TEXT,
    rating SMALLINT CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
    feedback TEXT,
    notes TEXT,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX marketing_leads_phone_idx ON marketing_leads(phone);
CREATE INDEX marketing_leads_status_idx ON marketing_leads(status, follow_up_on);
CREATE INDEX marketing_leads_created_idx ON marketing_leads(created_at DESC);

CREATE TABLE marketing_lead_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES marketing_leads(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('note', 'call', 'whatsapp', 'meeting', 'payment', 'status')),
    text TEXT,
    amount INTEGER CHECK (amount IS NULL OR amount > 0),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT marketing_lead_activities_payment_amount CHECK ((kind = 'payment') = (amount IS NOT NULL))
);
CREATE INDEX marketing_lead_activities_lead_idx ON marketing_lead_activities(lead_id, created_at DESC);
REVOKE ALL ON marketing_leads, marketing_lead_activities FROM anon, authenticated;
GRANT ALL ON marketing_leads, marketing_lead_activities TO service_role;

-- Thirumana Thagaval Maiyam / marriage bureau (migrations 034–037): admin-only bride/groom profiles, photos, proposals, share links and medical reports.
CREATE TABLE matrimony_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- Shown as the profile code, e.g. TM1001.
    profile_no INTEGER GENERATED BY DEFAULT AS IDENTITY (START WITH 1001) UNIQUE,
    gender TEXT NOT NULL CHECK (gender IN ('bride', 'groom')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'active', 'on_hold', 'engaged', 'married', 'rejected')),
    source TEXT NOT NULL DEFAULT 'admin' CHECK (source IN ('admin', 'web_form')),
    full_name TEXT NOT NULL,
    date_of_birth DATE NOT NULL,
    birth_time TIME,
    birth_place TEXT,
    birth_latitude DOUBLE PRECISION CHECK (birth_latitude IS NULL OR birth_latitude BETWEEN -90 AND 90),
    birth_longitude DOUBLE PRECISION CHECK (birth_longitude IS NULL OR birth_longitude BETWEEN -180 AND 180),
    birth_timezone TEXT,
    -- Zero-based like the porutham API: rasi 0 = Mesham, nakshatra 0 = Ashwini.
    rasi SMALLINT CHECK (rasi IS NULL OR rasi BETWEEN 0 AND 11),
    nakshatra SMALLINT CHECK (nakshatra IS NULL OR nakshatra BETWEEN 0 AND 26),
    pada SMALLINT CHECK (pada IS NULL OR pada BETWEEN 1 AND 4),
    lagnam SMALLINT CHECK (lagnam IS NULL OR lagnam BETWEEN 0 AND 11),
    horoscope_source TEXT CHECK (horoscope_source IS NULL OR horoscope_source IN ('family', 'computed')),
    horoscope_mismatch BOOLEAN NOT NULL DEFAULT FALSE,
    chevvai_dosham TEXT NOT NULL DEFAULT 'unknown' CHECK (chevvai_dosham IN ('yes', 'no', 'unknown')),
    rahu_ketu_dosham TEXT NOT NULL DEFAULT 'unknown' CHECK (rahu_ketu_dosham IN ('yes', 'no', 'unknown')),
    -- Migration 035: family = entered, computed = calculated from birth details (shown as "confirm with astrologer").
    chevvai_source TEXT CHECK (chevvai_source IS NULL OR chevvai_source IN ('family', 'computed')),
    rahu_ketu_source TEXT CHECK (rahu_ketu_source IS NULL OR rahu_ketu_source IN ('family', 'computed')),
    height_cm SMALLINT CHECK (height_cm IS NULL OR height_cm BETWEEN 120 AND 220),
    marital_status TEXT NOT NULL DEFAULT 'never_married'
        CHECK (marital_status IN ('never_married', 'divorced', 'widowed', 'awaiting_divorce')),
    religion TEXT,
    caste TEXT,
    sub_caste TEXT,
    gothram TEXT,
    kula_deivam TEXT,
    mother_tongue TEXT,
    education TEXT,
    occupation TEXT,
    employment_type TEXT CHECK (employment_type IS NULL OR employment_type IN
        ('government', 'private', 'business', 'self_employed', 'abroad', 'not_working')),
    -- Whole rupees per month.
    monthly_income INTEGER CHECK (monthly_income IS NULL OR monthly_income >= 0),
    work_location TEXT,
    native_place TEXT,
    city TEXT,
    district TEXT,
    state TEXT,
    country TEXT,
    father_name TEXT,
    father_occupation TEXT,
    mother_name TEXT,
    mother_occupation TEXT,
    siblings TEXT,
    family_type TEXT CHECK (family_type IS NULL OR family_type IN ('nuclear', 'joint')),
    assets TEXT,
    contact_name TEXT,
    contact_relation TEXT,
    -- E.164, e.g. +919876543210. Not unique: one family may register two children.
    phone TEXT NOT NULL,
    whatsapp TEXT,
    email TEXT,
    about TEXT,
    expectations TEXT,
    pref_age_min SMALLINT,
    pref_age_max SMALLINT,
    pref_castes TEXT,
    pref_locations TEXT,
    admin_notes TEXT,
    registration_fee INTEGER CHECK (registration_fee IS NULL OR registration_fee >= 0),
    fee_paid BOOLEAN NOT NULL DEFAULT FALSE,
    -- Migration 037: pre-marriage medical check. Results map a test key to 'normal' or 'abnormal'; missing = not done.
    -- Results and blood group appear on customer links and the PDF; medical_notes stays with the bureau.
    medical_check_pref TEXT CHECK (medical_check_pref IS NULL OR medical_check_pref IN ('required', 'preferred', 'not_needed')),
    blood_group TEXT CHECK (blood_group IS NULL OR blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    medical_tested_on DATE,
    medical_lab TEXT,
    medical_results JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(medical_results) = 'object'),
    medical_notes TEXT,
    -- SHA-256 of a short-lived token that lets the family attach photos right after the public form.
    upload_token_hash TEXT,
    upload_token_expires_at TIMESTAMPTZ,
    consent_at TIMESTAMPTZ,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX matrimony_profiles_gender_status_idx ON matrimony_profiles(gender, status);
CREATE INDEX matrimony_profiles_phone_idx ON matrimony_profiles(phone);
CREATE INDEX matrimony_profiles_created_idx ON matrimony_profiles(created_at DESC);

-- Photos and horoscope pages, resized in the browser (≤500 KB, thumbnail ≤40 KB). Served only to admins.
CREATE TABLE matrimony_photos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'photo' CHECK (kind IN ('photo', 'horoscope')),
    content_type TEXT NOT NULL CHECK (content_type IN ('image/jpeg', 'image/png', 'image/webp')),
    data BYTEA NOT NULL,
    thumb BYTEA,
    position SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX matrimony_photos_profile_idx ON matrimony_photos(profile_id, position);

-- Broker pipeline for one bride + one groom.
CREATE TABLE matrimony_proposals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bride_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    groom_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    stage TEXT NOT NULL DEFAULT 'suggested'
        CHECK (stage IN ('suggested', 'shared', 'talking', 'ponnu_paarthal', 'nichayam', 'married', 'dropped')),
    score SMALLINT,
    note TEXT,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT matrimony_proposals_pair UNIQUE (bride_id, groom_id)
);
CREATE INDEX matrimony_proposals_groom_idx ON matrimony_proposals(groom_id);

-- Customer shortlist links (migrations 036, 037). Only the SHA-256 of the master token is stored; each profile in the
-- shortlist has its own random link code (ref) that stops working when the master link is revoked or expires.
CREATE TABLE matrimony_shares (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    anchor_profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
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
CREATE INDEX matrimony_shares_anchor_idx ON matrimony_shares(anchor_profile_id, created_at DESC);

CREATE TABLE matrimony_share_items (
    share_id UUID NOT NULL REFERENCES matrimony_shares(id) ON DELETE CASCADE,
    profile_id UUID NOT NULL REFERENCES matrimony_profiles(id) ON DELETE CASCADE,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ref TEXT NOT NULL,
    PRIMARY KEY (share_id, profile_id)
);
CREATE INDEX matrimony_share_items_profile_idx ON matrimony_share_items(profile_id);
CREATE UNIQUE INDEX matrimony_share_items_ref_key ON matrimony_share_items(ref);

-- Medical report files (migration 037, PDF/JPG/PNG ≤1 MB). Broker-only: never served on customer links.
CREATE TABLE matrimony_documents (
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
CREATE INDEX matrimony_documents_profile_idx ON matrimony_documents(profile_id, created_at);

ALTER TABLE matrimony_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_photos ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_shares ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_share_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE matrimony_documents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON matrimony_profiles, matrimony_photos, matrimony_proposals, matrimony_shares, matrimony_share_items,
    matrimony_documents FROM anon, authenticated;
GRANT ALL ON matrimony_profiles, matrimony_photos, matrimony_proposals, matrimony_shares, matrimony_share_items,
    matrimony_documents TO service_role;

-- PIN code directory (migration 026); rows loaded by db/scripts/import_pincodes.py.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE pincode_areas (
    id SERIAL PRIMARY KEY,
    pincode TEXT NOT NULL CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    area TEXT NOT NULL,
    taluk TEXT NOT NULL DEFAULT '',
    district TEXT NOT NULL,
    state TEXT NOT NULL
);
CREATE INDEX pincode_areas_pincode_idx ON pincode_areas(pincode);
CREATE INDEX pincode_areas_area_trgm ON pincode_areas USING gin (lower(area) gin_trgm_ops);
CREATE INDEX pincode_areas_taluk_trgm ON pincode_areas USING gin (lower(taluk) gin_trgm_ops);
CREATE INDEX pincode_areas_district_trgm ON pincode_areas USING gin (lower(district) gin_trgm_ops);
REVOKE ALL ON pincode_areas FROM anon, authenticated;
GRANT ALL ON pincode_areas TO service_role;


-- Namma Ooru Offers (migration 038): local shop offer posters by PIN code, paid poster packs and boosts, likes/dislikes
-- (dislikes admin-only), reports and menu cards. Images and PDFs are stored compressed in the database.
CREATE TABLE offer_shops (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- NULL until an admin-added shop is claimed by signing in with owner_email (migration 040).
    owner_auth_id UUID,
    owner_email VARCHAR(254),
    slug VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL,
    category VARCHAR(24) NOT NULL,
    about VARCHAR(300) NOT NULL DEFAULT '',
    phone VARCHAR(10) NOT NULL,
    whatsapp VARCHAR(10),
    address VARCHAR(200) NOT NULL,
    area VARCHAR(100) NOT NULL DEFAULT '',
    district VARCHAR(100) NOT NULL DEFAULT '',
    pincode CHAR(6) NOT NULL CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    maps_url VARCHAR(500),
    order_url VARCHAR(500),
    profile_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    admin_note VARCHAR(300),
    view_count INTEGER NOT NULL DEFAULT 0,
    call_count INTEGER NOT NULL DEFAULT 0,
    whatsapp_count INTEGER NOT NULL DEFAULT 0,
    maps_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    -- Table QR (migration 043): scans, optional Google review link, last time the owner read reviews.
    scan_count INTEGER NOT NULL DEFAULT 0,
    google_review_url VARCHAR(500),
    reviews_seen_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_shops_owner_check CHECK (owner_auth_id IS NOT NULL OR owner_email IS NOT NULL)
);
CREATE INDEX offer_shops_owner_idx ON offer_shops(owner_auth_id);
CREATE INDEX offer_shops_unclaimed_idx ON offer_shops (lower(owner_email)) WHERE owner_auth_id IS NULL;
CREATE INDEX offer_shops_pincode_idx ON offer_shops(pincode);

CREATE TABLE offer_packs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    owner_auth_id UUID,
    -- 'admin' = given by an admin who collected the fee offline (amount may be 0); migration 040.
    -- 'free' = one of the first free offers; free_phone is the shop phone it was counted against (migration 042).
    -- With kind 'qr' (migration 043), 'free' is the 30-day QR trial.
    source VARCHAR(8) NOT NULL DEFAULT 'razorpay',
    free_phone VARCHAR(10),
    note VARCHAR(200),
    granted_by_auth_id UUID,
    video_slots INTEGER NOT NULL DEFAULT 3,
    kind VARCHAR(8) NOT NULL DEFAULT 'posters',
    offer_id UUID,
    amount_paise INTEGER NOT NULL,
    slots INTEGER NOT NULL DEFAULT 0,
    days INTEGER NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid')),
    razorpay_order_id VARCHAR(64) UNIQUE,
    razorpay_payment_id VARCHAR(64) UNIQUE,
    paid_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (slots >= 0 AND days > 0),
    CONSTRAINT offer_packs_amount_check CHECK (amount_paise >= 0 AND (amount_paise >= 100 OR source IN ('admin', 'free'))),
    CONSTRAINT offer_packs_source_check CHECK (source IN ('razorpay', 'admin', 'free')),
    CONSTRAINT offer_packs_kind_check CHECK (kind IN ('posters', 'boost', 'qr')),
    CONSTRAINT offer_packs_video_slots_check CHECK (video_slots >= 0)
);
CREATE INDEX offer_packs_shop_idx ON offer_packs(shop_id, status, expires_at);
CREATE INDEX offer_packs_free_phone_idx ON offer_packs(free_phone) WHERE source = 'free';
CREATE INDEX offer_packs_free_owner_idx ON offer_packs(owner_auth_id) WHERE source = 'free';
CREATE INDEX offer_packs_free_qr_idx ON offer_packs(free_phone) WHERE source = 'free' AND kind = 'qr';

CREATE TABLE offers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(16) NOT NULL UNIQUE,
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    pack_id UUID NOT NULL REFERENCES offer_packs(id) ON DELETE CASCADE,
    title VARCHAR(80) NOT NULL,
    details VARCHAR(400) NOT NULL DEFAULT '',
    discount_label VARCHAR(24) NOT NULL DEFAULT '',
    coupon_code VARCHAR(24),
    order_url VARCHAR(500),
    video_url VARCHAR(500),
    festival VARCHAR(20),
    poster BYTEA NOT NULL,
    poster_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    boosted_until TIMESTAMPTZ,
    -- Daily hours in India time (migration 039); both NULL = live all day.
    open_time TIME,
    close_time TIME,
    -- Owner's status for one India date; ignored on other days, so it resets by itself.
    today_status VARCHAR(12),
    today_status_date DATE,
    today_starts_at TIME,
    -- Set while the offer is turned off (migration 041): hidden from visitors, end date keeps running.
    paused_at TIMESTAMPTZ,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    hidden_reason VARCHAR(200),
    auto_check VARCHAR(8) NOT NULL DEFAULT 'skipped' CHECK (auto_check IN ('clean', 'skipped', 'error')),
    like_count INTEGER NOT NULL DEFAULT 0,
    dislike_count INTEGER NOT NULL DEFAULT 0,
    report_count INTEGER NOT NULL DEFAULT 0,
    view_count INTEGER NOT NULL DEFAULT 0,
    share_count INTEGER NOT NULL DEFAULT 0,
    click_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at),
    CONSTRAINT offers_daily_hours_check
        CHECK ((open_time IS NULL AND close_time IS NULL) OR (open_time IS NOT NULL AND close_time IS NOT NULL AND close_time > open_time)),
    CONSTRAINT offers_today_status_check
        CHECK (today_status IS NULL OR today_status IN ('out_of_stock', 'crowded', 'ending_soon', 'starts_at'))
);
CREATE INDEX offers_live_idx ON offers(status, ends_at);
CREATE INDEX offers_shop_idx ON offers(shop_id, ends_at);
CREATE INDEX offers_pack_idx ON offers(pack_id);

CREATE TABLE offer_votes (
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    value SMALLINT NOT NULL CHECK (value IN (-1, 1)),
    voted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (offer_id, auth_user_id)
);
CREATE INDEX offer_votes_recent_idx ON offer_votes(offer_id, voted_at);

CREATE TABLE offer_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    reason VARCHAR(12) NOT NULL CHECK (reason IN ('adult', 'abusive', 'fake', 'wrong_info', 'other')),
    note VARCHAR(300) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (offer_id, auth_user_id)
);

CREATE TABLE offer_menu_pages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    kind VARCHAR(8) NOT NULL CHECK (kind IN ('image', 'pdf')),
    content_type VARCHAR(32) NOT NULL,
    data BYTEA NOT NULL,
    size_bytes INTEGER NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_menu_pages_shop_idx ON offer_menu_pages(shop_id, position);

-- Private customer reviews from the table QR (migration 043). Only the shop owner reads them.
CREATE TABLE offer_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment VARCHAR(500) NOT NULL DEFAULT '',
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_reviews_shop_idx ON offer_reviews(shop_id, created_at DESC);
CREATE INDEX offer_reviews_client_idx ON offer_reviews(shop_id, client_key, created_at DESC);

-- Lucky draw on the table QR page (migration 044): one open draw per shop; entries = bill number + mobile + consent.
CREATE TABLE offer_draws (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    prize VARCHAR(80) NOT NULL,
    details VARCHAR(300) NOT NULL DEFAULT '',
    status VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'cancelled')),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    winner_entry_id UUID,
    picked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE INDEX offer_draws_shop_idx ON offer_draws(shop_id, created_at DESC);
CREATE UNIQUE INDEX offer_draws_one_open_idx ON offer_draws(shop_id) WHERE status = 'open';

CREATE TABLE offer_draw_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    draw_id UUID NOT NULL REFERENCES offer_draws(id) ON DELETE CASCADE,
    bill_no VARCHAR(24) NOT NULL,
    mobile CHAR(10) NOT NULL CHECK (mobile ~ '^[6-9][0-9]{9}$'),
    name VARCHAR(40) NOT NULL DEFAULT '',
    client_key CHAR(64) NOT NULL,
    disqualified BOOLEAN NOT NULL DEFAULT false,
    consent_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT offer_draw_entries_bill_key UNIQUE (draw_id, bill_no)
);
CREATE INDEX offer_draw_entries_mobile_idx ON offer_draw_entries(draw_id, mobile);

CREATE TABLE offer_members (
    auth_user_id UUID PRIMARY KEY,
    phone VARCHAR(10) CHECK (phone IS NULL OR phone ~ '^[6-9][0-9]{9}$'),
    pincode CHAR(6),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Owner-uploaded offer videos (migration 040) (YouTube Shorts / Instagram Reels links; only the cover image is stored).
CREATE TABLE offer_videos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES offer_shops(id) ON DELETE CASCADE,
    pack_id UUID NOT NULL REFERENCES offer_packs(id) ON DELETE CASCADE,
    source_url VARCHAR(500) NOT NULL,
    platform VARCHAR(10) NOT NULL CHECK (platform IN ('youtube', 'instagram')),
    title VARCHAR(80) NOT NULL,
    description VARCHAR(300) NOT NULL DEFAULT '',
    cover BYTEA,
    cover_url VARCHAR(300),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(8) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
    hidden_reason VARCHAR(200),
    play_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at),
    CHECK (cover IS NOT NULL OR cover_url IS NOT NULL)
);
CREATE INDEX offer_videos_live_idx ON offer_videos(status, ends_at);
CREATE INDEX offer_videos_shop_idx ON offer_videos(shop_id, ends_at);
CREATE INDEX offer_videos_pack_idx ON offer_videos(pack_id);

-- Paid big-banner (migration 040) (spotlight) placements for one PIN code, set by an admin who collects the fee offline.
CREATE TABLE offer_banners (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    pincode CHAR(6) NOT NULL CHECK (pincode ~ '^[1-9][0-9]{5}$'),
    starts_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at TIMESTAMPTZ NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    amount_paise INTEGER NOT NULL DEFAULT 0 CHECK (amount_paise >= 0),
    note VARCHAR(200) NOT NULL DEFAULT '',
    created_by_auth_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_at > starts_at)
);
CREATE INDEX offer_banners_area_idx ON offer_banners(pincode, ends_at);
CREATE INDEX offer_banners_offer_idx ON offer_banners(offer_id);

-- 2nd and 3rd swipe images of an offer (migration 041); the 1st stays in offers.poster/thumb.
CREATE TABLE offer_images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    position SMALLINT NOT NULL DEFAULT 1,
    image BYTEA NOT NULL,
    image_type VARCHAR(12) NOT NULL,
    thumb BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX offer_images_offer_idx ON offer_images(offer_id, position);

ALTER TABLE offer_shops ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_packs ENABLE ROW LEVEL SECURITY;
ALTER TABLE offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_votes ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_menu_pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_videos ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_banners ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_draws ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_draw_entries ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members, offer_videos,
    offer_banners, offer_images, offer_reviews, offer_draws, offer_draw_entries FROM anon, authenticated;
GRANT ALL ON offer_shops, offer_packs, offers, offer_votes, offer_reports, offer_menu_pages, offer_members, offer_videos,
    offer_banners, offer_images, offer_reviews, offer_draws, offer_draw_entries TO service_role;


-- Block Supabase's public REST API (anon key) from reading tables; the backend connects as owner and bypasses RLS.
DO $$
DECLARE
    t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    END LOOP;
END $$;

-- Profile images are stored as optimized objects, not database blobs. These
-- Supabase Storage statements are skipped for PostgreSQL providers without Storage.
DO $$
BEGIN
    IF to_regclass('storage.buckets') IS NOT NULL AND to_regclass('storage.objects') IS NOT NULL THEN
        INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
        VALUES ('profile-images', 'profile-images', TRUE, 1048576, ARRAY['image/webp'])
        ON CONFLICT (id) DO UPDATE SET
            public = EXCLUDED.public,
            file_size_limit = EXCLUDED.file_size_limit,
            allowed_mime_types = EXCLUDED.allowed_mime_types;

        EXECUTE 'DROP POLICY IF EXISTS profile_images_read_own ON storage.objects';
        EXECUTE 'DROP POLICY IF EXISTS profile_images_insert_own ON storage.objects';
        EXECUTE 'DROP POLICY IF EXISTS profile_images_update_own ON storage.objects';
        EXECUTE 'CREATE POLICY profile_images_read_own ON storage.objects FOR SELECT TO authenticated USING (bucket_id = ''profile-images'' AND (storage.foldername(name))[1] = (select auth.uid())::text)';
        EXECUTE 'CREATE POLICY profile_images_insert_own ON storage.objects FOR INSERT TO authenticated WITH CHECK (bucket_id = ''profile-images'' AND (storage.foldername(name))[1] = (select auth.uid())::text)';
        EXECUTE 'CREATE POLICY profile_images_update_own ON storage.objects FOR UPDATE TO authenticated USING (bucket_id = ''profile-images'' AND (storage.foldername(name))[1] = (select auth.uid())::text) WITH CHECK (bucket_id = ''profile-images'' AND (storage.foldername(name))[1] = (select auth.uid())::text)';
    END IF;
END $$;