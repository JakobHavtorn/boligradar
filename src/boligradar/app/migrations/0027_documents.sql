-- The documents that the user added to a home. The files are in the folder "documents", by their id.
CREATE TABLE home_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- never used again, so an old file cannot belong to a new document
    home_id INTEGER NOT NULL REFERENCES homes (id),
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    added TEXT NOT NULL,
    pages INTEGER NOT NULL
) STRICT;
CREATE INDEX home_documents_by_home ON home_documents (home_id);

-- What a model read in a document.
CREATE TABLE document_readings (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES home_documents (id),
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    result TEXT NOT NULL -- a `DocumentReading` as JSON
) STRICT;
CREATE INDEX document_readings_by_document ON document_readings (document_id);
