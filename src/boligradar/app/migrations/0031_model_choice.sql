-- The account and the models that the user chose on the page. No row means those of the settings.
CREATE TABLE model_choice (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    sign_in TEXT NOT NULL, -- the program, and its folder or provider
    reading TEXT NOT NULL,
    assistant TEXT NOT NULL
) STRICT;
