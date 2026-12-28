-- The questions of the household about a home, with the answers of a model.
CREATE TABLE exchanges (
    id INTEGER PRIMARY KEY,
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    body TEXT NOT NULL -- JSON
) STRICT;
CREATE INDEX exchanges_by_home ON exchanges (search_id, home_id);
