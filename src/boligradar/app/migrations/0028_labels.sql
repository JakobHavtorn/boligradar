-- What a person says about a text or some photos, to measure how often a model is right.
CREATE TABLE labels (
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    medium TEXT NOT NULL, -- "text" or "photos"
    at TEXT NOT NULL,
    material TEXT NOT NULL, -- the text, or the photos as JSON, as the person saw them
    facts TEXT NOT NULL, -- JSON: a value for each fact, or null for "not stated"
    PRIMARY KEY (listing_id, medium)
) STRICT;

-- What a model says about the same text or photos, only to measure it.
CREATE TABLE trials (
    id INTEGER PRIMARY KEY,
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    medium TEXT NOT NULL,
    at TEXT NOT NULL,
    material TEXT NOT NULL,
    model TEXT NOT NULL, -- the name that we asked for
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    result TEXT NOT NULL -- JSON: the facts, the time, the cost and the rejected claims
) STRICT;
CREATE INDEX trials_by_listing ON trials (listing_id, medium);
