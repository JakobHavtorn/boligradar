-- What one reading of all the texts and the photos of a home found, with the evidence of each fact.
-- The old tables `readings` and `photo_readings` stay until the new reading covers all homes; a later
-- migration removes them.
CREATE TABLE home_readings (
    id INTEGER PRIMARY KEY,
    home_id INTEGER NOT NULL REFERENCES homes (id),
    at TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    fingerprint TEXT NOT NULL, -- a hash of all the inputs, so that a change makes the reading old
    result TEXT NOT NULL -- the facts with their evidence, as JSON
) STRICT;
CREATE INDEX home_readings_by_home ON home_readings (home_id, id);

-- Every claim of the model, also the rejected ones, to count them for each fact.
CREATE TABLE home_reading_attempts (
    reading_id INTEGER NOT NULL REFERENCES home_readings (id),
    fact TEXT NOT NULL,
    number INTEGER NOT NULL, -- which try it was, from 1
    value TEXT NOT NULL, -- JSON
    evidence TEXT NOT NULL, -- JSON: what the claim rests on
    reasons TEXT NOT NULL -- JSON: why we rejected each piece of evidence. Empty when the claim holds.
) STRICT;
