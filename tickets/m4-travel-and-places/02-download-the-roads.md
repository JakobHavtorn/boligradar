# 02: Download the roads

**What to build:** The user downloads the roads of Denmark once, on the page or on the command line.

**Blocked by:** m4-01

**Status:** ready-for-agent

- [ ] The user starts it on the page, or with `boligradar roads download`. The page shows the progress, and the user can stop it. It shares its code with the download of the map
- [ ] It gets one file, once. It never starts or repeats by itself. After a fault it goes on where it stopped, and tries at most 3 times
- [ ] An earlier network stays in use until the new one is complete
- [ ] The downloaded file goes away after the build
- [ ] The page names OpenStreetMap, the date of the data and the size on the disk
- [ ] The demo has invented travel times, so that it works without a download
