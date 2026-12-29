-- The monthly cost now has heating. A search from before that keeps the meaning of its budget and its wishes, until
-- the user counts heating too.
UPDATE searches SET body = json_set(body, '$.budget.counts_heating', json('false'))
WHERE json_extract(body, '$.budget.max_monthly_cost') IS NOT NULL OR body LIKE '%"monthly_cost"%';
