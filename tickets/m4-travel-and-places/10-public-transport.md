# 10: Add public transport

**What to build:** A trip can use bus and train.

**Blocked by:** m4-04, and access to Rejseplanen

**Status:** needs-detail. Only the user can ask for access

Rejseplanen's [API 2.0](https://labs.rejseplanen.dk) is free for private use, up to 50,000 calls a month. Its help pages refuse programs, so we have not read its terms in full.

What the user does first:

- [ ] Asks for access to API 2.0 for private, non-commercial use, through the request form on Rejseplanen's Labs site. [About API 2.0](https://labs.rejseplan.dk/hc/en-us/articles/21554723926557-Om-API-2-0), read on 28 December 2026, points to the article "Adgang til data fra Labs" for the steps
- [ ] Writes the day of the request and the answer in this ticket. The key itself never goes into this repository

To find out first, by a person:

- How does one ask for access, and how long does it take?
- May we store the answers?

Then:

- [ ] It is off by default. Before the first request, the page says that the positions of homes and places go to Rejseplanen, and the user agrees
- [ ] The key stays in the data folder, like the other key
- [ ] Each home and trip is asked once, for one named weekday and time of arrival. The answer is stored with its date
- [ ] The number of calls in a month is counted, and stays below the limit
- [ ] The page names Rejseplanen, the day and the time of the search
