-- How many homes more than the limit of the settings the model may read by itself on a day. The user asks for each.
CREATE TABLE more_readings (
    day TEXT PRIMARY KEY, -- on the clock of the user
    homes INTEGER NOT NULL
) STRICT;
