-- 0 is no, 1 is maybe and 2 is yes. `person` is a name from the settings.
CREATE TABLE ratings (
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    person TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 0 AND 2),
    PRIMARY KEY (search_id, home_id, person)
) STRICT, WITHOUT ROWID;
