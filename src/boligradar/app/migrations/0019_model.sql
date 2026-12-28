-- The household allows one account of one provider to get data. No row means that the model is off.
CREATE TABLE model_consent (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    harness TEXT NOT NULL,
    provider TEXT NOT NULL,
    account TEXT NOT NULL,
    given TEXT NOT NULL
);

-- Each question to a model, also one without an answer. The text of the question is not here.
CREATE TABLE model_calls (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    purpose TEXT NOT NULL,
    harness TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    seconds REAL NOT NULL,
    cost TEXT, -- dollars at list price. NULL when the program does not say it.
    fault TEXT -- NULL when there is an answer
);
CREATE INDEX model_calls_at ON model_calls (at);
