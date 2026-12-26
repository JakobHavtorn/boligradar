-- What happened to a home. AUTOINCREMENT never gives an id twice, so "after this id" means "not seen yet".
CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    old_price TEXT,
    new_price TEXT
) STRICT;

CREATE INDEX events_by_home ON events (home_id, at);

-- What the user had seen of a search, and the criteria at that moment.
CREATE TABLE visits (
    search_id INTEGER PRIMARY KEY REFERENCES searches (id) ON DELETE CASCADE,
    last_event INTEGER NOT NULL,
    search TEXT NOT NULL
) STRICT;

INSERT INTO visits (search_id, last_event, search) SELECT id, 0, body FROM searches;
