-- The readers no longer read an email address from each listing. Each agent has one general contact
-- address in the code, from the contact page of its site, so the column holds nothing that we use.
ALTER TABLE listings DROP COLUMN email;
