# 02: Collect real homes from danbolig

**What to build:** `boligradar collect --postcode 8000` collects the houses and terraced houses for sale in a postcode from danbolig, and the list on the page shows them. A second run stores what changed.

**Blocked by:** 01

**Status:** ready-for-agent

Seen on 25 December 2026, verify before use: a POST to `/api/v1/properties/list` with `{"filters": [{"key": "SearchString", "value": "..."}], "orderBy": "relevant", "page": 1}` returns homes as JSON. There is also a `Polygon` filter. `isDanbolig` tells own listings from others. Own listing pages hold JSON-LD and a facts table.

- [ ] The adapter implements the `ListingSource` interface, and its parsers work without network access
- [ ] All basic fields are stored for every home, including homes from other agents
- [ ] For danbolig's own listings, these are also stored: owner cost, build year, energy label, bathrooms, toilets, floors, garage area, carport area, coordinates, posting date and full text
- [ ] The tool never opens links to other agents' homes
- [ ] It works with postcodes and with municipalities
- [ ] Each run stores a dated snapshot of a listing only when the listing changed
- [ ] A home that disappears becomes "gone", but not when the run failed or returned far fewer homes than the last run
- [ ] It follows the spec's rules for collecting: `robots.txt` on every run, one request at a time with a pause, repository URL in the user agent, stop on 403, 429 or a bot check
- [ ] A page that no longer looks as expected gives an error that names the missing part
- [ ] The search for danbolig's terms, its date and its result are recorded in the source's settings
- [ ] Tests use invented pages with the same structure
