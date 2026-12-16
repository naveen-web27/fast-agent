-- RightConnect schema · Local workforce hub
-- Workers, job posts, hires, experiences, reviews and contact-view logs (worker and expert/company).
-- Edit this file together with every migration that changes these tables, then run
--   python3 db/scripts/build_schema.py
-- to rebuild db/schema.sql (the single file used for a fresh database).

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
