-- What page 1 of a report states, so that the newest report of a kind counts. NULL when it does not say.
ALTER TABLE home_documents ADD COLUMN period_start TEXT;
ALTER TABLE home_documents ADD COLUMN period_end TEXT;
-- For an apartment: "home" or "common" (the common property). NULL for the other homes.
ALTER TABLE home_documents ADD COLUMN part TEXT;

-- The email address that the page of the selling agent states, to ask for the reports.
ALTER TABLE listings ADD COLUMN email TEXT;

-- The one folder that the user lets the tool watch for reports. No row: it watches nothing.
CREATE TABLE report_folder (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    path TEXT NOT NULL
) STRICT;

-- Each PDF file that the tool found in the folder. The tool never changes or deletes a file there.
CREATE TABLE report_files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    size INTEGER NOT NULL,
    modified TEXT NOT NULL, -- with the size, it tells a new file with the same name
    found TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('waiting', 'added', 'ignored')),
    suggestion TEXT NOT NULL, -- a `ReportSuggestion` as JSON
    UNIQUE (path, size, modified)
) STRICT;
