-- `error` also holds warnings of complete runs, so it cannot tell whether a run was complete.
ALTER TABLE runs RENAME COLUMN error TO message;
ALTER TABLE runs ADD COLUMN complete INTEGER NOT NULL DEFAULT 0;
UPDATE runs SET complete = 1 WHERE finished IS NOT NULL AND message IS NULL;
