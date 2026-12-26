-- What the address register said about a home. `street` and `postcode` are what we asked for, so a home whose
-- address changes is asked for again. `register_id` is NULL when the register has no such address.
CREATE TABLE address_lookups (
    home_id INTEGER PRIMARY KEY REFERENCES homes (id),
    street TEXT NOT NULL,
    postcode TEXT NOT NULL,
    looked_up TEXT NOT NULL,
    register_id TEXT,
    municipality TEXT,
    latitude REAL,
    longitude REAL
) STRICT;
