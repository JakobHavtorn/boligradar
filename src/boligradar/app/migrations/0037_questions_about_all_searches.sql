-- A question can also be about the homes of all searches. It then has no search, and stays when one is deleted.
CREATE TABLE new_exchanges (
    id INTEGER PRIMARY KEY,
    search_id INTEGER REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER REFERENCES homes (id) ON DELETE CASCADE,
    body TEXT NOT NULL, -- JSON
    CHECK (search_id IS NOT NULL OR home_id IS NULL)
) STRICT;
INSERT INTO new_exchanges SELECT id, search_id, home_id, body FROM exchanges;
DROP TABLE exchanges;
ALTER TABLE new_exchanges RENAME TO exchanges;
CREATE INDEX exchanges_by_home ON exchanges (search_id, home_id);
