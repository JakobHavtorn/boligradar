# 26: `app` has packages with an order

**What to build:** Someone who opens `app` sees its parts at once, and CI stops an import that goes the wrong way.

**Blocked by:** 25

**Status:** done

- [x] `app` has a package for each part, instead of about 100 modules side by side
- [x] CI checks that each package uses only those below it, and that a new module gets a place
- [x] Nothing else changes: the tests have only new import paths

Found while building:

- The imports already had this order, with one exception: the store of the labels used `Versions` from the desk of the model. `Versions` is now in `storage`.
- `cli.py` stays where it is, because the entry for the automatic start on each computer runs `boligradar.app.cli`. The migrations and the built page stay too.
- The tests stay in one folder. They mostly test several packages together.
