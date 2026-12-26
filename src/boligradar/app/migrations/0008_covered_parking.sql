-- One garage and one carport become a list, because a home can have several of each.
-- The old reader kept only the last garage of a page, so the pages of own listings are read once more.
UPDATE listings SET
    fields = json_set(json_remove(fields, '$.garage_area', '$.carport_area'), '$.covered_parking', json((
        SELECT nullif(json_group_array(json_object('kind', kind, 'area', area)), '[]') FROM (
            SELECT 'garage' AS kind, json_extract(listings.fields, '$.garage_area') AS area
            UNION ALL SELECT 'carport', json_extract(listings.fields, '$.carport_area')
        ) WHERE area IS NOT NULL
    ))),
    list_fields = json_set(json_remove(list_fields, '$.garage_area', '$.carport_area'), '$.covered_parking', json((
        SELECT nullif(json_group_array(json_object('kind', kind, 'area', area)), '[]') FROM (
            SELECT 'garage' AS kind, json_extract(listings.list_fields, '$.garage_area') AS area
            UNION ALL SELECT 'carport', json_extract(listings.list_fields, '$.carport_area')
        ) WHERE area IS NOT NULL
    ))),
    has_details = CASE WHEN own THEN 0 ELSE has_details END;

UPDATE snapshots SET
    fields = json_set(json_remove(fields, '$.garage_area', '$.carport_area'), '$.covered_parking', json((
        SELECT nullif(json_group_array(json_object('kind', kind, 'area', area)), '[]') FROM (
            SELECT 'garage' AS kind, json_extract(snapshots.fields, '$.garage_area') AS area
            UNION ALL SELECT 'carport', json_extract(snapshots.fields, '$.carport_area')
        ) WHERE area IS NOT NULL
    )));
