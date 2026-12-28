-- What the registers said about the place of a home. An answer counts only while the home has the address and
-- the point that we asked about. `answer` is NULL when the register has nothing about the place.
CREATE TABLE site_answers (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    register TEXT NOT NULL,
    street TEXT NOT NULL,
    postcode TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    looked_up TEXT NOT NULL,
    answer TEXT,
    PRIMARY KEY (home_id, register)
) STRICT;
