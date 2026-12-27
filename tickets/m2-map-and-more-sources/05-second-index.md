# 05: Find homes through home as well

**What to build:** home becomes the second index. The tool combines the homes from both indexes, and shows what each one misses.

**Blocked by:** m2-02, m2-04

**Status:** done

Why: with one index, we cannot see which homes it leaves out, and when it fails we find no new homes at all.

Seen on 27 December 2026:

- `robots.txt` of `home.dk` allows everything. `api.home.dk` has no `robots.txt`: it answers 404. We do not use that host, because the pages on `home.dk` are enough.
- **One municipality:** `/til-salg/<type>/<region>/<municipality>/`, with `?page=2` and so on. The type is `villa` or `raekkehus`. All 98 municipalities have a link.
- **One postcode:** no page takes a postcode. The search page at `/soeg/` does, but it gets its homes from `api.home.dk`. The page of a town is `/til-salg/<type>/<region>/<municipality>/<town>/`. We find the town of a postcode in the links of home's own cases, find its page in the sitemap of towns, and keep the homes with the right postcode.
- **An entry from another agent** has `isExternal: true`, address, coordinates, price, living area, plot size and a link through Boligsiden. Its `id` has the same form as the case number in danbolig's index, so it names the selling chain, and also Nybolig's own listing. It has no rooms and no energy label.
- A place without homes of a type answers 404, like a link that does not exist. So the adapter then checks that the page of the type for the whole country still exists.

Finding homes:

- [x] The adapter from ticket 02 also finds homes, for postcodes and for municipalities
- [x] When the entry already has the facts that we need, its page is still read only when we have a reader for the selling agent

Combining:

- [x] Two listings with the same address ID are one home. For a house, that is the ID of the house number. An apartment needs floor and door too
- [x] Without an address ID, two listings match only when the whole normalised address is equal
- [x] An uncertain match keeps the homes separate and flags them, so that the user can see the possible duplicate
- [x] Ratings, notes and price history stay when two stored homes become one, and nothing is lost if the match was wrong
- [x] The selling agent's value comes first, then the newest value from an index. Different prices or living areas show side by side

Gone and coverage:

- [x] A home is "gone" only when every index that is switched on, and that showed the home before, has completed a run without it
- [x] An index that fails, or shows far fewer homes than usual, never makes a home "gone". The other index still adds new homes
- [x] The page names the indexes behind a search. For each region it shows how many homes each index has, and how many only one of them has
- [x] The PR gives these numbers for a real region, without naming it
- [x] Switching home on or off marks no home as new or gone

Changed while building:

- **Pages of other agents:** the criterion said "only for home's own listings". An entry in home's index also names Nybolig's listing, so its page is read too, like for danbolig's entries.
- **Postcodes:** some have no case of home's own, so we cannot find their town. The collection then says that home does not cover the postcode, and that the municipality can be used. On 27 December, home had cases in 587 postcodes.
- **Combining moves nothing.** The later home points at the first one. So a wrong match can be taken back at any time, and the page has a button for it.
- **Two homes from one index** at one address stay apart and are flagged, because they can be two dwellings.
- A home that gets a new case number in its index is now "back on the market", and keeps its ratings and notes. Before, it was a new home.
- An address changes only when a source changes its own. Otherwise two sources that write it in different ways would send the home to the address register in every run.

Result on 27 December 2026, on a copy of a real database with two regions:

| | Region 1 | Region 2 |
|---|---|---|
| Homes for sale | 42 | 58 |
| danbolig shows | 41 | 58 |
| home shows | 40 | 52 |
| Only danbolig | 2 | 6 |
| Only home | 1 | 0 |

91 of 100 homes are in both indexes. 69 of them were matched by address, and 22 by home's case number. One pair is flagged as a possible duplicate.

Not in this ticket: apartments. Their address ID names the dwelling only when the listing states floor or door.
