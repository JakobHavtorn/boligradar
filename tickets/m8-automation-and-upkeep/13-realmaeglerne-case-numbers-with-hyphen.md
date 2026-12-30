# 13: Read RealMæglerne case numbers with a hyphen

**What to build:** A RealMæglerne case number with a hyphen, such as `123-4567(123)`, names RealMæglerne as the agent and leads to its own page.

**Blocked by:** none

**Status:** done, apart from the last point. It needs the next collection on the user's computer

The indexes show RealMæglerne case numbers in two forms: `1234567(123)` and `123-4567(123)`. `src/boligradar/sources/case_numbers.py` knows only the first. A home with the second form gets no chain and no seller listing. The search by address does not help, because RealMæglerne cannot find a home by address. So the page of the home is never read, and its facts stay unknown.

The real data on 29 December had 21 listings in the second form and 16 in the first. For an index number such as `123-4567(123)`, the link of the page is `/bolig/123-4567-<street>`: it keeps the hyphen.

- [x] `chain_of` gives "RealMæglerne" for both forms
- [x] `seller_listing` gives the case number of the page with the hyphen, `123-4567`, so the link is `/bolig/123-4567-<street>`
- [x] The first form keeps working as before
- [x] `parse_listing` accepts the page when its "Sagsnummer" has the hyphen. Check whether the page writes it with the hyphen, and compare the forms the same way

  Not checked on a real page: no request goes to a source during development. So `parse_listing` compares the numbers without the hyphen, and a page in either form is accepted.
- [x] Tests with invented case numbers in both forms, in the tests of `case_numbers` and of RealMæglerne
- [ ] After the next collection, the homes in the second form have the facts of their RealMæglerne page
