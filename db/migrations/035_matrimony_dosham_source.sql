-- Marriage bureau: remember whether each dosham was entered (family jathagam / office) or calculated from birth details.
-- A calculated dosham is shown as "may be — confirm with astrologer", never as a definite yes.
-- Run on dev first, then production, before deploying the matching backend. Safe to run more than once.
ALTER TABLE matrimony_profiles ADD COLUMN IF NOT EXISTS chevvai_source TEXT
    CHECK (chevvai_source IS NULL OR chevvai_source IN ('family', 'computed'));
ALTER TABLE matrimony_profiles ADD COLUMN IF NOT EXISTS rahu_ketu_source TEXT
    CHECK (rahu_ketu_source IS NULL OR rahu_ketu_source IN ('family', 'computed'));

-- Existing rows didn't record this. Where full birth details exist the value was most likely calculated, so mark it
-- `computed` (the cautious choice: it is shown as "confirm with astrologer"). The office can set it again by hand.
UPDATE matrimony_profiles SET
    chevvai_source = CASE WHEN chevvai_dosham = 'unknown' THEN NULL
        WHEN birth_time IS NOT NULL AND birth_latitude IS NOT NULL THEN 'computed' ELSE 'family' END,
    rahu_ketu_source = CASE WHEN rahu_ketu_dosham = 'unknown' THEN NULL
        WHEN birth_time IS NOT NULL AND birth_latitude IS NOT NULL THEN 'computed' ELSE 'family' END
WHERE chevvai_source IS NULL AND rahu_ketu_source IS NULL;
