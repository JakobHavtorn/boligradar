-- The page with which the household prepares a viewing. Only the last one of each home counts.
CREATE TABLE viewings (
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    body TEXT NOT NULL, -- JSON
    PRIMARY KEY (search_id, home_id)
) STRICT;
