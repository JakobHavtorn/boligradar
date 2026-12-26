CREATE TABLE homes (
    id INTEGER PRIMARY KEY,
    street TEXT NOT NULL,
    postcode TEXT NOT NULL,
    city TEXT NOT NULL,
    home_type TEXT NOT NULL
) STRICT;

CREATE TABLE listings (
    id INTEGER PRIMARY KEY,
    home_id INTEGER NOT NULL REFERENCES homes (id),
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    url TEXT NOT NULL,
    fields TEXT NOT NULL,
    UNIQUE (source, external_id)
) STRICT;

CREATE INDEX listings_by_home ON listings (home_id);
