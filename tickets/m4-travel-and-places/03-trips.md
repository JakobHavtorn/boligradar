# 03: Calculate the weekly travel time

**What to build:** A search can have places and trips. Each home then has the weekly travel time of the household and its longest trip.

**Blocked by:** m4-02

**Status:** ready-for-agent

The form is that of the specification, under "Places and travel time".

- [ ] A search has places. A place is fixed, with a name, an address and a point, or automatic: the closest of a kind
- [ ] An automatic place is closest to the home, or "on the way": the one that gives the lowest weekly time over all trips that use it. A home has one such place, not one for each trip
- [ ] A search has trips: a name, people, stops, times per week, a mode, and an own bike limit if needed
- [ ] The mode is automatic, bike, car or on foot. Automatic takes the bike when the whole trip by bike is within the limit, else the car
- [ ] Weekly time = the minutes x times per week x people. Each car leg adds the minutes to park and walk
- [ ] Two new fields: "weekly travel" in minutes, and "longest trip" in minutes. A search without trips has neither, and the page does not call them unknown
- [ ] One trip that cannot be calculated makes the weekly time unknown, and names the trip
- [ ] A person or a stop that does not exist is refused with a clear message, also in an imported file. So is a trip with fewer than two stops
- [ ] An old search and an old file still work
- [ ] A few hundred homes and 6 trips take less than a second, also after a change
- [ ] A search from a file, with invented addresses, proves the whole path in a test
