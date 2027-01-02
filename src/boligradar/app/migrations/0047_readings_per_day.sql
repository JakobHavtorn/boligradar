-- How many homes the model may read by itself each day, as the user chose on the page under "Model". No row
-- means the setting "readings_per_day" in the settings file.
CREATE TABLE readings_per_day (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    homes INTEGER NOT NULL CHECK (homes BETWEEN 0 AND 2000)
) STRICT;
