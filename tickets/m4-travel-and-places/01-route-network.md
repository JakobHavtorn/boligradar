# 01: Calculate routes on this computer

**What to build:** The user downloads the roads of Denmark once. After that, Boligradar can calculate a route by bike, by car or on foot between any two points, without a service on the internet.

**Blocked by:** nothing

**Status:** ready-for-agent

- [ ] A new module `travel`, which imports neither `app` nor the other modules. The import check covers it
- [ ] The user starts the download on the page, or with `boligradar roads download`. The page shows the progress, and the user can stop it. It works like the map
- [ ] The download gets one file, once. It never starts or repeats by itself. After a fault it tries at most 3 times
- [ ] An earlier network stays in use until the new one is complete. A stopped or broken build leaves no half network behind, and removes its files
- [ ] The downloaded file goes away after the build, because only the network and the places stay
- [ ] `Router` gives minutes and kilometres from many points to many points, for one mode. A pair without a route is None, and never 0
- [ ] The kind of bike and its speed are inputs
- [ ] The page names OpenStreetMap, the date of the data and the size on the disk
- [ ] Tests build a small invented network, or use a fake router. No test downloads anything
- [ ] It works on macOS and Linux with Python 3.12 and later. CI proves Linux
- [ ] The demo has invented travel times, so that it works without a download
