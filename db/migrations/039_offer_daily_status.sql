-- Oor Offers: daily offer hours and the owner's "today" status.
-- open_time/close_time are India time; both NULL = live all day (the default).
-- today_status (out_of_stock / crowded / ending_soon / starts_at) only counts on today_status_date (India date),
-- so it resets by itself the next day. today_starts_at is the "going live at" time for starts_at.
-- Run on dev first, then production, before deploying the matching backend. Safe to run twice.
ALTER TABLE offers
    ADD COLUMN IF NOT EXISTS open_time TIME,
    ADD COLUMN IF NOT EXISTS close_time TIME,
    ADD COLUMN IF NOT EXISTS today_status VARCHAR(12),
    ADD COLUMN IF NOT EXISTS today_status_date DATE,
    ADD COLUMN IF NOT EXISTS today_starts_at TIME;

ALTER TABLE offers DROP CONSTRAINT IF EXISTS offers_daily_hours_check;
ALTER TABLE offers ADD CONSTRAINT offers_daily_hours_check
    CHECK ((open_time IS NULL AND close_time IS NULL) OR (open_time IS NOT NULL AND close_time IS NOT NULL AND close_time > open_time));
ALTER TABLE offers DROP CONSTRAINT IF EXISTS offers_today_status_check;
ALTER TABLE offers ADD CONSTRAINT offers_today_status_check
    CHECK (today_status IS NULL OR today_status IN ('out_of_stock', 'crowded', 'ending_soon', 'starts_at'));
