-- What a model read in the text of a listing. The text stays as it was read, also when the agent changes it.
CREATE TABLE readings (
    id INTEGER PRIMARY KEY,
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    at TEXT NOT NULL,
    text TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    result TEXT NOT NULL -- the facts, as JSON
) STRICT;
CREATE INDEX readings_by_listing ON readings (listing_id);

-- Every claim of the model, also the rejected ones, to count them for each fact.
CREATE TABLE reading_attempts (
    reading_id INTEGER NOT NULL REFERENCES readings (id),
    fact TEXT NOT NULL,
    number INTEGER NOT NULL, -- which try it was, from 1
    value TEXT NOT NULL, -- JSON
    quote TEXT NOT NULL,
    rejected TEXT -- the reason. NULL when the claim holds.
) STRICT;
