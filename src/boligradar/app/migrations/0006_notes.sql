-- `body` is the JSON of the notes and the questions for the agent.
CREATE TABLE notes (
    home_id INTEGER PRIMARY KEY REFERENCES homes (id) ON DELETE CASCADE,
    body TEXT NOT NULL
) STRICT;
