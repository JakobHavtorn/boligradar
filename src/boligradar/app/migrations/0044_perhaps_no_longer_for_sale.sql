-- The runs in a row in which the site of the seller had no page for a home, while an index still listed it.
-- The count is on the listing of the index; the page is read through its seller. A page that the site gives
-- ends the count. Nothing of this is a status: the home stays "for sale", and its history shows nothing.
ALTER TABLE listings ADD COLUMN misses INTEGER NOT NULL DEFAULT 0;
ALTER TABLE listings ADD COLUMN first_miss TEXT;
ALTER TABLE listings ADD COLUMN missed_by TEXT;
