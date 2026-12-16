-- RightConnect schema · Security & storage (run last)
-- Turns on row level security for every public table and sets up the Supabase Storage bucket for profile images.
-- Edit this file together with every migration that changes these tables, then run
--   python3 db/scripts/build_schema.py
-- to rebuild db/schema.sql (the single file used for a fresh database).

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
