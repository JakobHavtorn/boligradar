-- Two stored homes can be the same home. Then the later one points at the first one, and nothing is moved. So
-- a match that was wrong goes away by setting the column to NULL.
ALTER TABLE homes ADD COLUMN same_as INTEGER REFERENCES homes (id);

-- Homes that may be the same, in both directions. Only homes that stand for themselves are here.
CREATE TABLE possible_duplicates (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    other_id INTEGER NOT NULL REFERENCES homes (id),
    PRIMARY KEY (home_id, other_id)
) STRICT, WITHOUT ROWID;

-- Homes that the user keeps apart, whatever their addresses say. The lower id comes first.
CREATE TABLE kept_apart (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    other_id INTEGER NOT NULL REFERENCES homes (id),
    PRIMARY KEY (home_id, other_id)
) STRICT, WITHOUT ROWID;

-- The address and the type as this result list gave them last: [street, postcode, city, home type]. Two lists
-- can write an address in different ways, and only a change by a list itself changes the home.
ALTER TABLE listings ADD COLUMN place TEXT;
UPDATE listings SET place = (
    SELECT json_array(street, postcode, city, home_type) FROM homes WHERE homes.id = listings.home_id
) WHERE id IN (SELECT listing_id FROM listing_areas);

-- The home whose notes include these ones. They stay here too, in case the match was wrong.
ALTER TABLE notes ADD COLUMN copied_to INTEGER REFERENCES homes (id);

-- Since when each index is switched on. The first run after that brings homes that are new to us only.
CREATE TABLE indexes (
    source TEXT PRIMARY KEY,
    on_since TEXT NOT NULL
) STRICT;
INSERT INTO indexes (source, on_since) SELECT source, min(started) FROM runs GROUP BY source;
