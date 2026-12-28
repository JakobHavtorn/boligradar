# 01: Calculate routes on this computer

**What to build:** A module that builds a road network from a file of OpenStreetMap, and calculates a route by bike, by car or on foot between two points.

**Blocked by:** nothing

**Status:** done

- [x] A new part of the module `travel`, which imports neither `app` nor the other modules
- [x] The build runs as a separate process, so that "stop" can end it. A stopped or broken build leaves no half network behind
- [x] `Router` gives minutes and kilometres for each pair of points, for one mode. A pair without a route is None, and never 0
- [x] `Router` asks for one route at a time, and never for the matrix of Valhalla. The list, the page of a home and the map use the same answer
- [x] Several threads can ask at the same time. Each uses its own planner, because a shared one stops the whole program. A test proves it
- [x] The speed of the bike on a flat road is an input
- [x] A route with a ferry says so
- [x] A test builds a small invented network with the real Valhalla, also on Linux in CI. No test downloads anything
- [x] The README names the systems that it works on: Linux, and macOS 15 or later with an Apple processor
