# 09: Read the plan, and the papers of an association

**What to build:** Three more kinds of documents, with the reader of ticket 08.

**Blocked by:** m5-07, m5-08

**Status:** done

- [x] **Local plan:** what the register does not state. This is rules about roofs, fences, carports and sheds, all-year living, and the numbers that the register leaves empty. The user opens the link that Plandata gives, and adds the file
- [x] Of 14 plans that we tried, 5 had no text on any page. They need the pictures of the pages
- [x] **Association and sale:** the accounts, the minutes, the by-laws and the sales prospectus. The model looks for the shared debt, planned works, rises in the fees, and rules about pets and letting
- [x] **Energy label report:** the proposals, with the price and the saving that the report states
- [x] An amount from a document shows only as a quote with its page. It never becomes part of a cost, unless the user confirms it
- [x] The page says that this is no legal advice

## Notes

- The first version of this ticket said that Boligradar downloads the plan when the user asks. `robots.txt` of `dokument.plandata.dk` refuses all programs, so Boligradar does not. The page says how to add the plan by hand.
- The model gets no question about the share, the floors and the height when the register states them for every plan at the home.
- An amount stays a quote. Boligradar has no button that puts it into a cost: the user types it there.
- `claude-haiku-5-5` read one invented document of each kind. It took only the rules for the part of the plan with the home. No real document was read.
