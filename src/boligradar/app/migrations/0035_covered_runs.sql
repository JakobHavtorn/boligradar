-- Whether the index could ask about the area. An area that it does not cover never makes the area due again.
ALTER TABLE runs ADD COLUMN covered INTEGER NOT NULL DEFAULT 1;
