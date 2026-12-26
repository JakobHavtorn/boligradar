-- A home can now have two listings: one from the index, and one from the seller's own page.
-- A page that is older than the index's entry counts less, so the history must say when that was the case.
ALTER TABLE snapshots ADD COLUMN is_read INTEGER NOT NULL DEFAULT 0;
UPDATE snapshots SET is_read = (SELECT has_details FROM listings WHERE listings.id = listing_id);
