# 10: Add public transport

**What to build:** A trip can use bus and train.

**Blocked by:** m4-04, and access to Rejseplanen

**Status:** needs-detail. Rejseplanen makes no new keys before March 2027. Until then, the open data is the only way

Rejseplanen's [API 2.0](https://labs.rejseplanen.dk) is free for private use, up to 50,000 calls a month. Its help pages refuse programs, so we have not read its terms in full.

What the user does first:

- [x] Asks for access to API 2.0 for private, non-commercial use, through the request form on Rejseplanen's Labs site. [About API 2.0](https://labs.rejseplan.dk/hc/en-us/articles/21554723926557-Om-API-2-0), read on 28 December 2026, points to the article "Adgang til data fra Labs" for the steps
- [ ] Writes the day of the request and the answer in this ticket. The key itself never goes into this repository

## The request

Sent on 30 December 2026, in Danish. It says that the program is small and helps one family to look for a home, that it uses public transport and estimated travel times to work, and that it stays well below the 50,000 free calls a month.

## The answer

Came on 30 December 2026, in Danish. In short:

- Rejseplanen has the request, and makes the process of access automatic. It expects to make new API users again from March 2027.
- We need not ask again. Rejseplanen writes when it is ready.
- Until then, it points to its open data, which needs no approval: GTFS, NeTEx and SIRI-ET ([open data](https://labs.rejseplan.dk/hc/articles/24750139021341)). It suggests building an own route planner from it with OpenTripPlanner or a similar program.

So the first question below has its answer: by the form, and no keys before March 2027. The user decides between two ways:

- **Wait for the key.** The criteria below stay as they are.
- **Use the open data now.** The timetables come as files, and a route planner on this computer answers each trip. Then no position of a home leaves the computer, and there is no limit of calls. It costs a program that runs beside Boligradar, and a new download of the timetables each week. Find out first: the terms of the open data, the size of the files, and what OpenTripPlanner needs to run.

To find out first, by a person:

- [x] How does one ask for access, and how long does it take? See "The answer"
- May we store the answers?

Then:

- [ ] It is off by default. Before the first request, the page says that the positions of homes and places go to Rejseplanen, and the user agrees
- [ ] The key stays in the data folder, like the other key
- [ ] Each home and trip is asked once, for one named weekday and time of arrival. The answer is stored with its date
- [ ] The number of calls in a month is counted, and stays below the limit
- [ ] The page names Rejseplanen, the day and the time of the search
