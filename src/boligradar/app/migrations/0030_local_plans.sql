-- Where the tool fetched a document. NULL when the user added it.
ALTER TABLE home_documents ADD COLUMN url TEXT;

-- The documents of local plans that we asked for. The files are in the folder "local-plans".
CREATE TABLE plan_files (
    url TEXT PRIMARY KEY NOT NULL,
    at TEXT NOT NULL,
    problem TEXT, -- why there is no file. NULL when there is one
    has_text INTEGER NOT NULL DEFAULT 0 -- whether any page has text, and is not only a picture
) STRICT;

-- The homes that got a plan. One that the user removed from a home does not come back.
CREATE TABLE plan_deliveries (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    url TEXT NOT NULL,
    PRIMARY KEY (home_id, url)
) STRICT;
