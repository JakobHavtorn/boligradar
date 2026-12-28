-- What the household wants a model to answer for every home. The key follows from the text, so the same
-- question has the same key on every computer, and gets its old answers back.
CREATE TABLE own_questions (
    key TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    text TEXT NOT NULL,
    at TEXT NOT NULL
) STRICT;
