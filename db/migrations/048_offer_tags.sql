-- Namma Ooru Offers: product-type tags on offers (tester feedback: filter by product type, not only shop category).
-- * offers.tags: up to 8 lowercase product types the owner picks or types (for example {biryani,grill,chicken}).
--   The feed's product chips (GET /offers?product=biryani) match these tags exactly, and also offers whose title,
--   details, discount or tags mention the type's words, so older untagged offers still show.
-- Run on dev first, then production, after 047 and before deploying the matching backend. Safe to run twice.
ALTER TABLE offers ADD COLUMN IF NOT EXISTS tags VARCHAR(24)[] NOT NULL DEFAULT '{}';
DO $$ BEGIN
    ALTER TABLE offers ADD CONSTRAINT offers_tags_check CHECK (cardinality(tags) <= 8);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
CREATE INDEX IF NOT EXISTS offers_tags_idx ON offers USING GIN (tags);
