# 02: Read home's own pages

**What to build:** For a home that the chain home sells, the tool reads the page on home.dk. The owner cost, build year, plot size, parking and text then come from there, and the link opens that page. danbolig is still the only index that finds homes. A later ticket adds home as the second one.

**Blocked by:** m2-01

**Status:** ready-for-agent

This comes before address IDs, because danbolig's case number already names the page. The two listings belong to the same home without comparing addresses.

Why home before Nybolig: the tool can find and read the pages of both. home's page holds all its facts as JSON, and also gives the garage, carport and basement areas and whether the home is sold. Nybolig's page gives fewer facts, in an HTML table. The way that this ticket connects a page to a home must also fit Nybolig, which comes next.

## What we saw

Seen on 26 December 2026 on two listing pages, one house and one terraced house. Verify before use.

- **Terms:** no terms for use of the website found, by a web search and through the links on its pages. There is no `tdmrep.json`. `robots.txt` allows everything.
- **Sitemap:** `https://home.dk/sitemaps/case.xml` lists 5,909 cases in one file of 0.9 MB. A link looks like `/salg/huse-villaer/<street>-<number>-<postcode>-<city>/sag-<case>/`. Terraced houses are under `/salg/raekkehus/`.
- **Case number:** the first 10 digits of danbolig's `propertyId` are home's case number: `1230004567123hom` is `sag-1230004567`. In a test, 22 of 23 homes were in the sitemap this way, all at the right address. We do not know why one was missing.
- **Change dates:** about 95% of the `lastmod` dates in the sitemap are from this month. They do not show that a listing changed.
- **Page:** `<script id="__NUXT_DATA__">` holds JSON in Nuxt's format: a flat list, where each value in an object or a list is the position of the real value. The home is under `case-<case>`.

| Our fact | In `case-<case>` |
|---|---|
| Price, owner cost per month | `offer.cashPrice.amount`, `offer.ownerCostsTotalMonthlyAmount.amount` |
| Living area, plot size | `stats.floorArea`, `stats.plotArea` |
| Rooms, bathrooms, floors | `stats.rooms`, `stats.bathrooms`, `stats.floors` |
| Build year, energy label | `stats.yearBuilt` (a date), `stats.energyLabel` |
| Garage, carport | `stats.hasGarage`, `stats.garageArea`, `stats.carportArea` |
| Coordinates, posting date | `address.latitude`, `address.longitude`, `listingDate` |
| Text | `headline`, `subHeadline`, `salesPresentationDescription` |
| Sold | `isSold`. `isUnderSale` seems to mean that a sale is in progress. We have not seen it as true, so it does not make a home "sold" |

`null` means that the page does not state the fact. On one page `carportArea` was 25 while `hasGarage` was `null`. We have not seen what a missing owner cost looks like: check that a 0 is not stored as a real cost.

## Finding and reading the page

- [ ] A source can read pages without being an index. `ListingSource` is split into finding homes and reading pages, and danbolig does both
- [ ] The adapter for home finds a page by the case number from danbolig, through the sitemap. It reads the sitemap at most once per round of collecting, and only when a page must be read
- [ ] The page is rejected when its case number or its address is not that of the home
- [ ] A case that is not in the sitemap keeps the home as it is, and the collection says how many there were
- [ ] A page is read when it is new, when danbolig's entry changes, or when it has a problem and the reader has a new version. The sitemap's dates are not used
- [ ] The reader follows "Reading a page" in the spec: a changed part costs only its own facts
- [ ] home has its own switch in the settings, with the result of the search for terms beside it
- [ ] When home.dk refuses us or does not answer, danbolig's collection still completes, and the page says that home was not read

## Storing and showing

- [ ] The page is a second listing of the same home, with its own source, link and values. Nothing from danbolig is overwritten
- [ ] The home shows the selling agent's value first, then the index's value. When danbolig's entry has changed and the page is not read again yet, danbolig's value comes first
- [ ] When the two disagree on price or living area, the house page shows both with their sources
- [ ] A home is "gone" when no index shows it any more. danbolig is the only index today, but the rule must hold for several. A page that is missing or cannot be read never makes a home "gone". A page that says "sold" makes it "sold"
- [ ] One home with two listings appears once in the list, counts once in the numbers, and gives one "new" and one "changed price" event
- [ ] The house page links straight to home.dk, instead of a web search and Boligsiden's link
- [ ] Homes that are already stored get their pages in the next collection, without a first run from scratch

## Checks

- [ ] Tests use invented pages and an invented sitemap with the same structure
- [ ] After a real collection, the PR says for what share of home's listings the owner cost is known, without addresses or prices

Not in this ticket: using home as an index, Nybolig's pages, matching on addresses, and the basement area.
