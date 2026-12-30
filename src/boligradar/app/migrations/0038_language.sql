-- The language that the user chose for the page and for what a model writes. Without a row, the page takes
-- the language of the browser, and a model answers in the language of the question.
CREATE TABLE language (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    code TEXT NOT NULL CHECK (code IN ('en', 'da'))
) STRICT;
