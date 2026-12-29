-- Earlier sales of a home. `source` tells who gave the sale: "by_hand" for the user.
CREATE TABLE sales (
    id INTEGER PRIMARY KEY,
    home_id INTEGER NOT NULL REFERENCES homes (id),
    source TEXT NOT NULL,
    date TEXT NOT NULL,
    price TEXT NOT NULL,
    is_normal INTEGER NOT NULL,
    note TEXT NOT NULL,
    UNIQUE (home_id, date, price)
) STRICT;
