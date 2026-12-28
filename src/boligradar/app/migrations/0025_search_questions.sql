-- A question can also be about all homes of a search. It then has no home.
CREATE TABLE new_exchanges (
    id INTEGER PRIMARY KEY,
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER REFERENCES homes (id) ON DELETE CASCADE,
    body TEXT NOT NULL -- JSON
) STRICT;
INSERT INTO new_exchanges SELECT id, search_id, home_id, body FROM exchanges;
DROP TABLE exchanges;
ALTER TABLE new_exchanges RENAME TO exchanges;
CREATE INDEX exchanges_by_home ON exchanges (search_id, home_id);
