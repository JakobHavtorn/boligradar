# 01: Start the tool and see a list of homes

**What to build:** `boligradar serve` starts the tool on the local computer. The web page shows a list of invented homes that come from the database. This sets up the package, module borders, web page build, tests and CI that every other ticket uses.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `boligradar serve` starts the API and the page with one command, and listens on localhost only
- [ ] The API rejects requests with a foreign `Host` or `Origin` header, and a test checks both
- [ ] The settings name the people in the household
- [ ] The page lists address, home type, price, area and rooms from SQLite
- [ ] The page has the prototype's header, table style and colours, in light and dark
- [ ] The table works by keyboard: arrow keys move through the homes, Enter opens one, `?` lists the shortcuts
- [ ] A command fills the database with invented homes for development
- [ ] The database lives in a data folder outside the repository, and a setting can move it
- [ ] The database has versioned migrations
- [ ] The modules from the spec exist, and CI fails when a module imports `app` or another module
- [ ] `facts.py` and its tests move into the extraction module, and all of its tests still pass
- [ ] The extraction schema rejects `has_covered_parking` = false together with a non-empty `covered_parking` list
- [ ] CI runs lint, type check and tests for Python and the web page
- [ ] `AGENTS.md` states the commands to set up, run, test and lint
