-- What we know about each key. The key itself has a file of its own, and never stands here.
CREATE TABLE keys (
    id TEXT PRIMARY KEY,
    added TEXT, -- when the user gave it to Boligradar. NULL when the user made the file by hand
    made TEXT, -- the day when the service made it, as the user says
    worked TEXT, -- when the service last accepted it
    new_made TEXT, -- the same day for a new key that waits to replace this one
    is_hidden INTEGER NOT NULL DEFAULT 0 -- whether the user wants no notice while there is no key
) STRICT;
