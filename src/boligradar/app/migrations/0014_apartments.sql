-- The home types that a run asked for, in alphabetical order. Only these can be new or gone because of it.
ALTER TABLE runs ADD COLUMN home_types TEXT NOT NULL DEFAULT 'house,terraced_house';

-- The case number that the selling agent gave the home. Indexes write it in the same way.
ALTER TABLE listings ADD COLUMN case_number TEXT;

-- Whether the register's answer is about a house number, which several apartments can share. Earlier lookups
-- found the address as it was written, so only an address with a floor or a door named one dwelling.
ALTER TABLE address_lookups ADD COLUMN is_house_number INTEGER NOT NULL DEFAULT 1;
UPDATE address_lookups SET is_house_number = street NOT LIKE '%,%';
