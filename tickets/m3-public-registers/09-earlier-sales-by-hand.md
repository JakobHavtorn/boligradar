# 09: Copy earlier sales from OIS by hand

**What to build:** A person opens OIS with one click, copies the page with the sales, and pastes it. Boligradar reads the sales from the text, and shows them beside the asking price.

**Blocked by:** m3-01, for the property number

**Status:** done

[OIS](https://www.ois.dk) shows the registered sales of a property, free for private people. Its terms allow only single lookups by hand: "enhver automatiseret indhentning af data fra denne side er således ikke tilladt". They also forbid publishing the data. A button that sends the request is code that gets the data, also when a person presses it. So the button only opens OIS in the browser. Boligradar sends no request to OIS, not even in a test.

- [x] The page of a home copies the property number and opens OIS. We found no documented link to one property, so the person pastes the number in the search
- [x] Boligradar reads the sales from the pasted text. The person sees them before they are stored
- [x] A person can type a sale: date, price and an optional note. They can remove each sale
- [x] A sale can be marked as "not a normal sale", such as a sale in the family or of several properties together. Such a sale is shown, but not used in calculations. The reader marks it when the text says so
- [x] The page shows the last normal sale beside the asking price: the difference, and the change per year
- [x] It also shows how much prices in that part of the country rose in the same time, from the open table [EJ56](https://www.statistikbanken.dk/EJ56) of Danmarks Statistik
- [x] Sales stay in the local database. They survive when the home is sold, returns, or is combined with another
- [x] The stored form also suits sales from the register (10), with the source of each sale

**To check with a real page:** nobody could look at a page of OIS while building this, so the reader knows two usual forms of such pages: one sale on a line, and a label with its value beside or under it. If it finds nothing in a real page, the person can type the sale, and the reader must learn the form.
