-- The email of a home goes to the local shop that handles the sale, never to the head office of a chain.
-- Each listing names its shop: by its number on the chain's site, or by the link to the shop's page. A shop
-- lives in a table of its own, and the page of the shop states its address. `read_at` holds when we last
-- tried to read that page, so that the collector asks again after 90 days. A shop whose listing names no
-- link has no page to read, so the address stays missing and the general address of the agent counts only
-- when the agent has a single office.
CREATE TABLE shops (
    id INTEGER PRIMARY KEY,
    agent TEXT NOT NULL,     -- the chain that the shop belongs to
    key TEXT NOT NULL,       -- the number of the shop on the chain's site, or the link to its page
    number TEXT,             -- the number of the shop, when a page states one
    link TEXT,               -- the page of the shop on the chain's site
    name TEXT,               -- what a page calls the shop
    email TEXT,              -- the general address of the shop, when we have read one
    read_at TEXT,            -- when we last tried to read the page of the shop
    UNIQUE(agent, key)
);

ALTER TABLE listings ADD COLUMN shop_id INTEGER REFERENCES shops(id);
