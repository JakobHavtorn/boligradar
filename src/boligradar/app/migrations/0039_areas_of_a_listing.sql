-- Each read of the homes asks for the areas of each listing. Without this, it reads the whole table each time.
CREATE INDEX listing_areas_by_listing ON listing_areas (listing_id);
