-- The addresses of the photos on the page of a listing, in its order. The files are in the folder "photos".
CREATE TABLE listing_photos (
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    position INTEGER NOT NULL,
    url TEXT NOT NULL,
    caption TEXT,
    is_floor_plan INTEGER NOT NULL,
    PRIMARY KEY (listing_id, position)
) STRICT;

-- What a model saw in the photos of a listing.
CREATE TABLE photo_readings (
    id INTEGER PRIMARY KEY,
    listing_id INTEGER NOT NULL REFERENCES listings (id),
    at TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    offered TEXT NOT NULL, -- JSON: the addresses of all photos that the listing had
    shown TEXT NOT NULL, -- JSON: the addresses of those that the model got
    result TEXT NOT NULL -- the facts, as JSON
) STRICT;
CREATE INDEX photo_readings_by_listing ON photo_readings (listing_id);
