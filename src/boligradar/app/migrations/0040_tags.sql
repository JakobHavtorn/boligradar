-- The user's own tags. One of them is "Favourite": it always exists, and the page shows it as a star.
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    colour TEXT NOT NULL CHECK (colour IN ('grey', 'teal', 'blue', 'green', 'purple', 'pink')),
    is_favourite INTEGER NOT NULL DEFAULT 0 CHECK (is_favourite IN (0, 1))
) STRICT;

CREATE UNIQUE INDEX one_favourite ON tags (is_favourite) WHERE is_favourite = 1;

INSERT INTO tags (name, colour, is_favourite) VALUES ('Favourite', 'teal', 1);

-- The tags of each home, for all searches. A combined home has the tags of all its homes.
CREATE TABLE home_tags (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    tag_id INTEGER NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
    PRIMARY KEY (home_id, tag_id)
) STRICT, WITHOUT ROWID;
