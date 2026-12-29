-- What people think of a home. One person can write several, such as one before and one after a viewing. The id
-- is random, so that two copies of the database never give the same one to two assessments.
CREATE TABLE assessments (
    id TEXT PRIMARY KEY,
    search_id INTEGER NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes (id) ON DELETE CASCADE,
    person TEXT NOT NULL,
    rating INTEGER CHECK (rating BETWEEN 0 AND 2), -- 0 is no, 1 is maybe and 2 is yes
    text TEXT NOT NULL,
    written TEXT, -- NULL for a rating from before this table
    changed TEXT -- NULL when it is as it was first written
) STRICT;
CREATE INDEX assessments_by_home ON assessments (search_id, home_id);
INSERT INTO assessments
    SELECT lower(hex(randomblob(16))), search_id, home_id, person, rating, '', NULL, NULL FROM ratings;
DROP TABLE ratings;
