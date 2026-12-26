-- Homes that were invented for development are easy to add again, so nothing is moved.
DELETE FROM listings;
DELETE FROM homes;

DROP TABLE listings;

CREATE TABLE listings (
    id INTEGER PRIMARY KEY,
    home_id INTEGER NOT NULL REFERENCES homes (id),
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    url TEXT NOT NULL,
    own INTEGER NOT NULL,
    agent TEXT,
    status TEXT NOT NULL,
    fields TEXT NOT NULL,       -- the result list completed by the listing's own page
    list_fields TEXT NOT NULL,  -- the result list only: a change here means that the page is read again
    text TEXT,
    has_details INTEGER NOT NULL DEFAULT 0,
    first_seen TEXT NOT NULL,
    updated TEXT NOT NULL,
    UNIQUE (source, external_id)
) STRICT;

CREATE INDEX listings_by_home ON listings (home_id);

-- Which searches showed a listing. A listing that is missing from one of them later may be gone.
CREATE TABLE listing_areas (
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    area TEXT NOT NULL,
    PRIMARY KEY (area, listing_id)
) STRICT, WITHOUT ROWID;

-- What a listing said, each time it changed.
CREATE TABLE snapshots (
    id INTEGER PRIMARY KEY,
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    taken TEXT NOT NULL,
    status TEXT NOT NULL,
    fields TEXT NOT NULL
) STRICT;

CREATE INDEX snapshots_by_listing ON snapshots (listing_id, id);

CREATE TABLE runs (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    area TEXT NOT NULL,
    started TEXT NOT NULL,
    finished TEXT,
    found INTEGER,
    error TEXT
) STRICT;

CREATE INDEX runs_by_area ON runs (source, area, id);
