# 10: Add public transport

**What to build:** A trip can use bus and train.

**Blocked by:** m4-04, and access to Rejseplanen

**Status:** needs-detail. Rejseplanen makes no new keys before March 2027. The research below is ready-for-agent, and the user chooses the way after it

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
- **Use the open data now.** The timetables come as files, and a route planner on this computer answers each trip. Then no position of a home leaves the computer, and there is no limit of calls. It costs a program that runs beside Boligradar, and a new download of the timetables now and then.

The open data needs a route planner because it only holds the timetables. API 2.0 is a HAFAS ReST service with a `trip` service, which finds the trip from one place to another ([About API 2.0](https://labs.rejseplanen.dk/hc/articles/21554723926557)). GTFS and NeTEx are files of all stops, lines and departures, and SIRI-ET is a stream of delays. None of them answers "from A to B at 8:00". A route planner reads the files and answers that. Rejseplanen names OpenTripPlanner.

Boligradar already has one: the car trips go through Valhalla on this computer, on the OpenStreetMap file of Denmark (`travel/router.py`, `travel/network.py`). Valhalla can also plan trips by public transport from GTFS, and the Python package that we install has its tools for it: `valhalla_ingest_transit` and `valhalla_convert_transit`. So the first question is whether Valhalla is enough, before any new program.

## Research before the user chooses

**Status of this part:** ready-for-agent. A written answer in this ticket, with a source and the day of reading for each point. No code in Boligradar, and no download of the full data without the user's yes. A trial with a small invented GTFS file is fine.

The open data, from [Oversigt over udstillede data](https://labs.rejseplanen.dk/hc/da/articles/24750139021341-Oversigt-over-udstillede-data):

- [ ] GTFS: how to get it, and whether it needs a request. The answer of Rejseplanen says no approval, but a search summary said "free on request from Labs". How far ahead it goes, and how often it changes. Searches said at least two months and every 14 days: confirm
- [ ] NeTEx and SIRI-ET: they need a profile at the National Access Point (Dataudveksleren). Who can make one, and do we need either when GTFS has the timetables?
- [ ] The terms of each: may a private program store the files and the trips that it finds? Is a credit needed?
- [ ] The size of the GTFS files of Denmark

The route planner:

- [ ] Valhalla first: can the package that Boligradar installs build its tiles with the GTFS of Denmark, and answer a trip by bus and train at one time of day? Try it with a small invented GTFS file in a test, not the full data. What does it add to the time and the disk of building the tiles? Does it handle trips that change between lines, and walks to and from the stops?
- [ ] OpenTripPlanner, only if Valhalla is not enough: what it needs to run (Java version, memory and disk for Denmark), how long it takes to build its graph, and whether it can use the OpenStreetMap file that Boligradar already has
- [ ] Others that may be lighter, such as MOTIS or r5. Compare them with OpenTripPlanner on memory, start time, licence, and whether they give the time of a trip at one time of day
- [ ] Can the program run only when Boligradar asks, or must it run all the time?
- [ ] Whether a trip can be found with no program beside Boligradar: a small search in Python straight on the GTFS files. What would it lose against OpenTripPlanner?

The answer:

- [ ] A short recommendation: wait for the key, use Valhalla, use OpenTripPlanner or another program, or search in Python. With the cost of each for the user: what to install, and what runs on the computer

To find out first, by a person:

- [x] How does one ask for access, and how long does it take? See "The answer"
- May we store the answers?

Then:

- [ ] It is off by default. Before the first request, the page says that the positions of homes and places go to Rejseplanen, and the user agrees
- [ ] The key stays in the data folder, like the other key
- [ ] Each home and trip is asked once, for one named weekday and time of arrival. The answer is stored with its date
- [ ] The number of calls in a month is counted, and stays below the limit
- [ ] The page names Rejseplanen, the day and the time of the search
