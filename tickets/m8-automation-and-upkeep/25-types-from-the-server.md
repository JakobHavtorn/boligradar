# 25: The page takes its types from the server

**What to build:** When a view on the server changes, the type check of the page finds each place that must follow. Nobody writes the same type twice.

**Blocked by:** 24

**Status:** done

- [x] `npm run types` writes the types of the page from the models of the server
- [x] The page has no hand-written copy of a type that the server sends
- [x] CI fails when the written file is not up to date
- [x] The page says that a lake is on the plot when the register says so

Found while building:

- The server sent the distance to a lake or stream, the area of protected nature and its share of the plot as text. The page compared the text "0" with the number 0, so for a lake on the plot it said "None on the plot". They are numbers now. Answers that are stored as text can still be read.
- The page said "string" for some values that are one of a few words, such as the status of a home. It now knows the words.
- The comments on the fields of the types now stand only at the models in Python.
- The path of a request and the type of its answer still stand beside each other by hand, in `send<House>(...)`.
