# 09: Enter earlier sales by hand

**What to build:** A person opens the page of the home at OIS with one click, types in its earlier sales, and sees them beside the asking price.

**Blocked by:** m3-01, for the property number in the link

**Status:** ready-for-agent

[OIS](https://www.ois.dk) shows the registered sales of a property, free for private people. Its terms allow only single lookups by hand: "enhver automatiseret indhentning af data fra denne side er således ikke tilladt". They also forbid publishing the data. So the tool only makes a link. It sends no request to OIS, not even in a test.

- [ ] The page of a home has a link to its page at OIS. Find the form of the link by hand in a browser
- [ ] A person can add, change and remove a sale: date, price and an optional note
- [ ] A sale can be marked as "not a normal sale", such as a sale in the family or of several properties together. Such a sale is shown, but not used in calculations
- [ ] The page shows the last sale beside the asking price: the difference, and the change per year
- [ ] Sales stay in the local database. They survive when the home is sold, returns, or is combined with another
- [ ] The stored form also suits sales from the register (10), with the source of each sale

Look at first: Statistics Denmark has an open price index for property sales. If it has an index for the area and the type of home, show how much prices rose in the same time.
