-- How many homes the model reads at the same time, as the page chose it. Without a row the settings
-- file counts.
CREATE TABLE reading_at_once (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    homes INTEGER NOT NULL -- how many homes the model reads at the same time
) STRICT;
