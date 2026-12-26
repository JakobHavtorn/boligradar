-- A page with a changed part gives its other facts. It is read again when the reader has a new version.
ALTER TABLE listings ADD COLUMN problems TEXT NOT NULL DEFAULT '[]';
ALTER TABLE listings ADD COLUMN reader_version INTEGER NOT NULL DEFAULT 0;
