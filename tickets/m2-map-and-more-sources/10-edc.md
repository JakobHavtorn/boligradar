# 10: Read EDC's own pages

**What to build:** For a home that EDC sells, the tool reads the page on edc.dk, in the same way as ticket 03 does for Nybolig. EDC is off by default, because its terms restrict automated use and this repository is public. Each user decides.

**Blocked by:** m2-05

**Status:** done

Seen on 27 December 2026 on two houses, one terraced house and one apartment, and then on the pages of 13 homes in the real check.

- **Terms:** they stand at `https://www.edc.dk/om-edc/politikker/ansvarsfraskrivelse/`. Downloads for personal, non-commercial use are allowed. The section "Forbud mod Tekst- og datamining" prohibits text and data mining and automated analysis, and says that others need a written agreement with EDC to use its data. `robots.txt` allows everything except `/umbraco` and `/swagger`.
- **Case number:** it has 8 digits, and the indexes write it unchanged. The first 3 digits are the office. In a test, 13 of the 14 homes with such a number were in EDC's sitemap with the same postcode and address. The last one has the number of an EDC office too, but EDC's sitemap has neither its number nor its address. We do not know why.
- **Sitemap:** `/sitemap-cases-1.xml` has the cases of all types that EDC itself sells: 11,565, of them 4,853 houses and 386 terraced houses. The link is `/alle-boliger/<type>/<postcode>-<town>/<street>/<case>/`. Homes for rent, projects, farms and business premises have links of another form, and the reader leaves them out.
- **Page:** Next.js makes the page and puts its data in the scripts. The data has the case number, the address, the coordinates, the text, whether the home is sold, and the fact tables with a fixed name for each row.
- **Rooms:** "Rum/værelser" says `7/5`: 7 rooms, and 5 of them are "værelser". danbolig agrees with the first number on all 13 pages. The JSON-LD gives only the second one, so we do not use it.
- **Posting date:** the page has none. It states the days for sale ("Liggetid"), so the reader counts back from the day when it reads the page. The date can be one day off.
- **Garage, carport, bathrooms and toilets:** no page has a row for them, so the reader stores none.
- **Sold:** the data has `isSold`. It was false on all pages, so we have not seen a page of a sold home.

For apartments (ticket 09), seen on one page:

- **Sitemap:** the same file, with the types `ejerlejlighed` (839), `villalejlighed` (25) and `andelsbolig` (74).
- **Address:** the page's data has floor and door, as in "Prøvevej 7, 1. tv, Landsby". `street_without_village` keeps them. The JSON-LD leaves out the door.
- **Labels:** "Elevator" and "Altan/terrasse" say "Ja" or "Nej", under the names `elevator` and `balcony`. The JSON-LD has the floor as `floorLevel`. The page had no row for an association fee.

**EDC as an index: no.** Its own homes add nothing in the user's regions. EDC's sitemap has 13 houses and terraced houses in the two postcodes there, and danbolig and home already show all 13. This rests on two postcodes on one day. We did not ask EDC's search for homes of other agents. A third index would add requests to a site whose terms restrict automated use. Look at this again if danbolig or home stops working.

- [x] The adapter uses the interface from ticket 02
- [x] It finds the page through one sitemap file, and reads that file once in a run
- [x] The page is rejected when its case number or its address is not that of the home
- [x] Price, owner cost, living area, plot size, rooms, floors, build year, year of rebuilding, energy label, coordinates, posting date, sold or not, and text are stored
- [x] A 0 or an empty value is unknown
- [x] A garage or carport counts only when a fact on the page states it. Its name in the text or in a photo is not enough
- [x] The reader follows "Reading a page" in the spec
- [x] EDC has its own switch in the settings, off by default. The settings template, the README and the spec state the restriction in its terms, so that each user can decide
- [x] When edc.dk refuses us or does not answer, the other sources still complete
- [x] Tests use invented pages and an invented sitemap with the same structure
- [x] The PR says for what share of EDC's homes each fact is known, without addresses or prices
- [x] The ticket says whether EDC is worth using as an index, and what the answer rests on

Changed while building: this ticket was "Add EDC and Estate". Estate has ticket 13 now, and LokalBolig has ticket 12.
