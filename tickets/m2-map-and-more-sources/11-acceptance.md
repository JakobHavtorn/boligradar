# 11: Accept the milestone with real searches

**What to build:** Proof that the milestone's "Done when" list holds, and a list of what to improve.

**Blocked by:** m2-03, m2-07, m2-08, m2-09, m2-10, m2-12, m2-13

**Status:** done

- [x] Each item under "Done when" in the PRD is checked, with the result in this ticket
- [x] The share of homes with a known owner cost is measured for each agent
- [x] For each source, the stored values of a few homes are compared with their pages. The household chose 2 homes for each agent
- [x] The automatic end-to-end test covers the map, a drawn region and a home with two listings, with invented data
- [x] The PR contains no real addresses, budgets or listings

## Result

Measured on 27 December 2026, on copies of a real database with two searches, and on one more postcode for apartments. All six sources were on, also EDC.

| "Done when" | Result |
|---|---|
| Every home with a found address is on the map, and the page counts the rest | Yes. 86 of 86 homes that the searches ask for have a found address and a point |
| A drawn region collects and ranks like a region of postcodes | Yes. A drawing around each of three postcodes gave the same homes in the same order: 35, 51 and 83 |
| A home that two indexes show appears once, with links to its listings | Yes. 80 of 86 homes are in both indexes, and no address is in the list twice |
| The page says how many homes each index has, and how many only one has | Yes. danbolig shows 86, and 6 of them are missing at home |
| When one index fails, no home becomes "gone" | Yes. With home refusing us, all homes stayed for sale, and danbolig completed. No new home came on the market during the check, so only the automatic tests prove that new ones still arrive |
| The share of homes with a known owner cost | 67 of 86, or 78%. It was 8% in milestone 1 |
| An apartment has a monthly cost and a score that suit it | Yes. 83 apartments have a score, and 56 have a monthly cost. A plot does not apply to any of them. Maintenance is 59 kr. per m² |

The owner cost by the agent that sells the home, for houses and then for apartments:

| Agent | Houses | Apartments |
|---|---|---|
| Nybolig | 20 of 21 | 22 of 22 |
| home | 18 of 19 | 5 of 6 |
| EDC | 11 of 12 | 18 of 20 |
| LokalBolig | 10 of 10 | 3 of 3 |
| danbolig | 7 of 8 | 6 of 6 |
| Estate | 1 of 1 | 2 of 2 |
| Agents that we cannot name | 0 of 15 | 0 of 24 |

**Stored values against the pages:** we compared 9 facts and the address of 11 homes with the text that the page shows, without the parsers of the tool. Each agent had 2 homes, and Estate had its only one.

- One fact was wrong, and is now right: the data of home calls a number `bathrooms` that its page shows as "Antal toiletter". So the tool stored toilets as bathrooms. We saw the label on 4 of 6 pages of home, each time with the same number.
- The rooms of Nybolig and Estate differ from the row "Stue/Værelser" on the page. We take the total from the page's data. For Nybolig the two agree. For the one home of Estate the data has one room more, and danbolig agrees with the data.
- All other values that we store were on the pages.

## What to improve

1. **Agents without a name:** all homes without a known agent lack the owner cost. They are 15 of the 19 houses without one. Several of them share the ending `dan` or the form `LL…lok` in the case number. Find out who they are.
2. **Mistakes in the settings file:** a block that is there twice stops the program with a long Python error. Name the file, the line and the way to solve it.
3. **An index that fails:** it gets no more requests in that round. The page says so for the first region only. For the other regions, it still shows the last complete run without a word.
4. **Stored homes that no search asks for:** they keep an old price and the status "for sale". Searches and comparisons leave them out, but the page of such a home does not say that it is old.
5. **Tests:** the reader tests use invented pages, so they could not find the wrong label. Repeat the comparison with real pages for each new reader.
