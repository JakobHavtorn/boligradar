-- The place that the user chose for a home, instead of the one that Boligradar chose. `place` is its name in
-- the search, such as "daycare". `name` is that of the real one, such as "Børnehuset Solen".
CREATE TABLE place_choices (
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    place TEXT NOT NULL,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    longitude REAL NOT NULL,
    latitude REAL NOT NULL,
    PRIMARY KEY (search_id, home_id, place)
) STRICT, WITHOUT ROWID;
