# 05: Find homes through home as well

**What to build:** home becomes the second index. The tool combines the homes from both indexes, and shows what each one misses.

**Blocked by:** m2-02, m2-04

**Status:** ready-for-agent

Why: with one index, we cannot see which homes it leaves out, and when it fails we find no new homes at all.

Seen on 26 December 2026. Verify before use:

- `https://home.dk/til-salg/` lists 40,492 homes, 12 on each page, with `?page=2` and so on. The data is JSON in the page, as on the listing pages.
- Each entry has an address, coordinates, price, areas, a link and `isExternal`. The first page had home's own homes only. The total is far higher than the 5,909 cases in home's sitemap, so the rest should be from other agents.
- **To find out first:** how to ask for one postcode or one municipality, and what an entry from another agent looks like. If a region cannot be asked for, stop and report it. Do not read all 3,375 pages.
- The page names an API at `api.home.dk/search/`. Read that host's `robots.txt` before any use of it.

Finding homes:

- [ ] The adapter from ticket 02 also finds homes, for postcodes and for municipalities
- [ ] When the entry already has the facts that we need, its page is still read only for home's own listings

Combining:

- [ ] Two listings with the same address ID are one home. For a house, that is the ID of the house number. An apartment needs floor and door too
- [ ] Without an address ID, two listings match only when the whole normalised address is equal
- [ ] An uncertain match keeps the homes separate and flags them, so that the user can see the possible duplicate
- [ ] Ratings, notes and price history stay when two stored homes become one, and nothing is lost if the match was wrong
- [ ] The selling agent's value comes first, then the newest value from an index. Different prices or living areas show side by side

Gone and coverage:

- [ ] A home is "gone" only when every index that is switched on, and that showed the home before, has completed a run without it
- [ ] An index that fails, or shows far fewer homes than usual, never makes a home "gone". The other index still adds new homes
- [ ] The page names the indexes behind a search. For each region it shows how many homes each index has, and how many only one of them has
- [ ] The PR gives these numbers for a real region, without naming it
- [ ] Switching home on or off marks no home as new or gone
