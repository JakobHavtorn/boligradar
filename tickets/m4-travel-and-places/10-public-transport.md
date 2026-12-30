# 10: Add public transport

**What to build:** A trip can use bus and train.

**Blocked by:** m4-04

**Status:** done, with the open GTFS file of Rejseplanen and Valhalla. The user compares 10 trips with rejseplanen.dk. No key is needed, so the request for API 2.0 is no longer needed either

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

**Status of this part:** done on 30 December 2026, apart from the points about the open data, which wait for the user. A written answer in this ticket, with a source and the day of reading for each point. No code in Boligradar, and no download of the full data without the user's yes. A trial with a small invented GTFS file is fine.

The open data, from [Oversigt over udstillede data](https://labs.rejseplanen.dk/hc/da/articles/24750139021341-Oversigt-over-udstillede-data):

- [ ] GTFS: how to get it, and whether it needs a request. The answer of Rejseplanen says no approval, but a search summary said "free on request from Labs". How far ahead it goes, and how often it changes. Searches said at least two months and every 14 days: confirm
- [ ] NeTEx and SIRI-ET: they need a profile at the National Access Point (Dataudveksleren). Who can make one, and do we need either when GTFS has the timetables?
- [ ] The terms of each: may a private program store the files and the trips that it finds? Is a credit needed?
- [ ] The size of the GTFS files of Denmark

The pages of Rejseplanen Labs and of transit.land refuse programs (HTTP 403), so the four points above wait for the user to read them in a browser. Ask Rejseplanen if the pages do not say it.

On 30 December 2026 the user read [Om GTFS Schedule (Static)](https://labs.rejseplan.dk/hc/da/articles/21639730766877-Om-GTFS-Schedule-Static) in a browser. Its link to the download, [article 21955284037405](https://labs.rejseplan.dk/hc/da/articles/21955284037405), answers "Du har ikke tilladelse til at få adgang til denne side". So today the GTFS is not open to everyone, although the answer of Rejseplanen calls it free of approval. The user asked Rejseplanen the same day why, and waits for the answer.

If the GTFS stays closed, look at the NeTEx of the National Access Point (Dataudveksleren): who can make a profile there, and whether a program can turn NeTEx into GTFS for Valhalla.

The route planner:

- [x] Valhalla first: can the package that Boligradar installs build its tiles with the GTFS of Denmark, and answer a trip by bus and train at one time of day? Try it with a small invented GTFS file in a test, not the full data. What does it add to the time and the disk of building the tiles? Does it handle trips that change between lines, and walks to and from the stops?
- [x] OpenTripPlanner, only if Valhalla is not enough: what it needs to run (Java version, memory and disk for Denmark), how long it takes to build its graph, and whether it can use the OpenStreetMap file that Boligradar already has
- [x] Others that may be lighter, such as MOTIS or r5. Compare them with OpenTripPlanner on memory, start time, licence, and whether they give the time of a trip at one time of day
- [x] Can the program run only when Boligradar asks, or must it run all the time?
- [x] Whether a trip can be found with no program beside Boligradar: a small search in Python straight on the GTFS files. What would it lose against OpenTripPlanner?

The answer:

- [x] A short recommendation: wait for the key, use Valhalla, use OpenTripPlanner or another program, or search in Python. With the cost of each for the user: what to install, and what runs on the computer

## Results of the research

Read and tried on 30 December 2026.

### Recommendation: use Valhalla, after two checks by the user

Valhalla, which Boligradar already installs for the car trips, plans trips by bus and train from GTFS. So no new program runs, no position of a home leaves the computer, and there is no limit of calls. Before any code:

1. The user reads the pages of the open data in a browser: how to get the GTFS, its terms, and whether we may store it and the trips. Programs cannot read them.
2. With the user's yes, one trial with the real GTFS of Denmark: the time, memory and disk of the build, and 10 trips that the user knows, against rejseplanen.dk.

If Valhalla fails the trial, MOTIS comes next. Waiting for the key of March 2027 stays possible, but sends the positions of homes to Rejseplanen.

### Valhalla: the trial

The trial used the installed `pyvalhalla` 3.9.3 and an invented road with an invented bus line in GTFS. It ran outside the repository.

- The three steps work: `valhalla_ingest_transit`, then `valhalla_convert_transit`, then `valhalla_build_tiles`, with `mjolnir.transit_feeds_dir` and `mjolnir.transit_dir` in the config.
- A trip with the costing `multimodal` and a time of departure gives the walk, the wait, the bus and the walk. Leaving at 08:00 it takes the bus of 08:10, in 21.9 minutes, against 58.9 minutes on foot. Leaving at 08:35 it misses the bus of 08:40 and takes the one of 09:10, in 46.9 minutes. Both are right.
- A stop links to the nearest junction of the roads, and the walk between them counts. A stop 50, 125 and 250 m from a junction gave 22.5, 23.4 and 24.9 minutes. At 500 m the walk missed the bus, and the trip took the next one. That is right too. In one trial a stop at the dead end of a road gave a strange trip. Look at this with the real data.
- **No time of arrival.** It answers "Arrive by for multimodal not implemented yet". So Boligradar asks for a few times of departure, and keeps the latest that arrives in time.
- **No walking when no bus runs.** On a Saturday without buses it answers "No path could be found". Boligradar must then ask for a walk itself. [Issue 6070](https://github.com/valhalla/valhalla/issues/6070) reports the same.
- The schedules reach as far as the calendar of the GTFS: trips in December 2027 worked.
- Not tried: a change between two lines, trains, and the size of the real data.

From the sources:

- The documentation of Valhalla names `valhalla_build_transit`, and an [issue from January 2025](https://github.com/valhalla/valhalla/issues/5049) says that it is out of date. So the trial is the better source here.
- Tiles must be built again when the timetable changes.
- No realtime. [Issue 5381](https://github.com/valhalla/valhalla/issues/5381) about GTFS-Realtime is closed.
- Recent faults with transit are fixed: a crash in multimodal trips ([6355](https://github.com/valhalla/valhalla/issues/6355), closed September 2026), and an exit through the wrong node of a station ([6406](https://github.com/valhalla/valhalla/issues/6406), closed October 2026).
- No figure for the build of a country with GTFS. The maintainers say that a build of the whole world needs 32 GB of memory ([issue 6201](https://github.com/valhalla/valhalla/issues/6201)). Denmark with buses needs far less, but measure it.

### The others

| | OpenTripPlanner 2 | MOTIS | R5 |
|---|---|---|---|
| Runs on | Java 25, one JAR | One program, or Docker for amd64 and arm64 | Java, built from source, with MongoDB |
| Memory | Finland with all data: "a bit over 10 GB" ([requirements](https://docs.opentripplanner.org/en/latest/System-Requirements/)) | No figure. It says "low memory usage" | No figure for routing |
| One trip at a time | Yes, by GraphQL | Yes, `GET /api/v6/plan` with `arriveBy` ([openapi.yaml](https://github.com/motis-project/motis/blob/master/openapi.yaml)) | No: it is for analysis of access, and has no stable API ([README](https://github.com/conveyal/r5)) |
| Runs all the time | Yes, as a server. The graph can be saved and loaded again | Yes, as a server | Yes, as a server |
| Licence | LGPL | MIT | MIT |

- OpenTripPlanner needs a lot of memory for a laptop that runs Boligradar too.
- MOTIS is the best second choice: one program, small, with a time of arrival. Whether it runs on a Mac without Docker is not confirmed.
- R5 does not fit.
- Valhalla runs inside Boligradar, as it does for the cars. It is no server of its own.

### A search in Python

A search such as RAPTOR straight on the GTFS files is a few hundred lines. It needs no new program, and gives a time of arrival. It loses the walks on real roads: it can only use the distance in a straight line to and from the stops, or ask Valhalla for each walk. This is our own judgement, not a source. It is a way out if Valhalla fails and MOTIS does not run on a Mac.

## The open GTFS file

On 30 December 2026 a standard answer of Rejseplanen to the first request pointed to a GTFS file that is open to all: `https://www.rejseplanen.info/labs/GTFS.zip`. It needs no key and no profile. The site has no `robots.txt`. So the API is not needed for trip planning: Boligradar downloads a newer file now and then, in place of a key to renew.

What it gives up against API 2.0:

- No delays. GTFS has the timetables only, and SIRI-ET has the delays.
- The file covers about three months, so the times get old. The page shows the day of the download.
- Each new file means that the network is built again.

### The file

Downloaded once on 30 December 2026, with the User-Agent of Boligradar. Not in the repository.

- 51.7 MB, `Last-Modified` 23 December 2026. The answer has `Last-Modified`, so a second download asks with `If-Modified-Since`.
- 26 operators, 1,541 lines, 133,829 trips, 37,221 stops and 3.7 million stop times. Buses, trains, metro, ferries, and 160 lines on demand.
- The calendar covers 23 December 2026 to 24 March 2027. `transfers.txt` is there. `frequencies.txt` is empty.
- `attributions.txt` names Rejseplanen. The page gives the credit "Timetables from Rejseplanen".
- Reading the days of the file takes 0.4 seconds. The normal weekday with the most departures is Thursday 28 January 2027.

### The build of Denmark

On an Apple computer, with the roads of Geofabrik of the same day:

| Step | Time | Peak memory | Disk |
|---|---|---|---|
| `valhalla_ingest_transit`, all threads | 5.3 min | 8.0 GB | 760 MB, removed after the build |
| `valhalla_ingest_transit`, 2 threads | 11.4 min | 3.7 GB | |
| `valhalla_convert_transit` | 1.7 min | 1.2 GB | |
| `valhalla_build_tiles` | 1.0 min | 5.6 GB | 689 MB of tiles, against 520 MB without timetables |

Boligradar reads the timetables on 2 threads: 8 GB is too much beside the page on many computers. The whole build takes about 15 minutes.

### Trips on the real data

Public places only, to arrive on Thursday 28 January 2027:

| Trip | Arrive by | Leave | Minutes | Planned in |
|---|---|---|---|---|
| København H to Aarhus H | 12:00 | 08:51 | 167 | 4.1 s |
| Nørreport to DTU Lyngby | 09:00 | 08:21 | 37 | 0.4 s |
| Roskilde station to Køge station | 08:00 | 07:33 | 25 | 0.2 s |
| Odense station to Svendborg station | 17:00 | 15:51 | 57 | 0.4 s |
| Aalborg station to Aalborg Airport | 07:30 | no route | | 0.0 s |

The first four look right, but a person must compare them with rejseplanen.dk. The airport gave no route, not even a walk: the point that we used is probably too far from a road. Look at it in the comparison.

### How Boligradar plans it

- The network keeps its two inputs, the roads and the timetables. New timetables build the network again from the kept roads, with no download from Geofabrik. New roads keep the timetables.
- Valhalla plans only from a time to leave. So Boligradar halves the time between the walk and the time of arrival, about 8 routes, until it has the last time to leave that still arrives in time, to the minute.
- A trip with more stops goes from the last leg back: each leg must arrive when the next one leaves. The minutes count the waits between lines.
- When no line is faster, or none runs, the leg is a walk. The page says "No line is faster than the walk".
- Without timetables, a trip by public transport says so, and the week is unknown.

## Criteria

- [x] A trip can be "By public transport", with a time to arrive at its last stop, 08:00 by default
- [x] The timetables come from the open GTFS file. No key, and no position of a home leaves the computer
- [x] The window "Data" shows the day of the download and the days that the timetables cover, with a button for newer ones. It also holds the map and the roads
- [x] `boligradar download timetables` does the same without the page
- [x] A download of the same file again is not made: `If-Modified-Since`
- [x] The page names Rejseplanen, and says that the times have no delays
- [x] Tests on an invented road with an invented bus line: the last bus that arrives in time, the walk when no bus is faster, and the walk before the first bus
- [ ] A person compares 10 trips with rejseplanen.dk, as in m4-11
