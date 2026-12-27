-- The home types that a run asked for, in alphabetical order. Only these can be new or gone because of it.
ALTER TABLE runs ADD COLUMN home_types TEXT NOT NULL DEFAULT 'house,terraced_house';
