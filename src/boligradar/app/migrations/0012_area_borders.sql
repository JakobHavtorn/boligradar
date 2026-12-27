-- The official border of each postcode and municipality of a search, for the map only.
CREATE TABLE area_borders (
    kind TEXT NOT NULL,
    code TEXT NOT NULL,
    looked_up TEXT NOT NULL,
    -- As the coordinates of a GeoJSON MultiPolygon in WGS84. NULL when the register does not have the area.
    polygons TEXT,
    PRIMARY KEY (kind, code)
) STRICT;
