-- What the user says about a fact that a model read. It wins over the model, also after the next reading.
CREATE TABLE fact_corrections (
    home_id INTEGER NOT NULL REFERENCES homes (id),
    fact TEXT NOT NULL,
    value TEXT NOT NULL, -- JSON. null when the user only rejects what the model read.
    at TEXT NOT NULL,
    PRIMARY KEY (home_id, fact)
) STRICT;
