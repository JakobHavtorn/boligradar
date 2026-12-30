# 14: Lakes and streams, protected or not

**What to build:** The search finds a lake or a stream on the plot or within 100 m also when no law protects it. The page of a home says which water is protected.

**Blocked by:** m3-13

**Status:** done

The register of protected nature of m3-13 leaves out a lot of water. GeoDanmark, the detailed map of the state and the municipalities, has it, and the key for Datafordeler opens it.

| Source | Gives |
|---|---|
| `GEODKV_Soe` | Lakes and ponds, as areas |
| `GEODKV_Vandloebsmidte` | Streams, as lines, with the type: open, in a pipe, through a lake |
| The two maps of m3-13 | Which of them are protected, and the few that GeoDanmark lacks |

- [x] "Lake or pond on the plot" and "Stream on the plot" count all water on the map, protected or not
- [x] New fields: "Lake or pond within 100 m" and "Stream within 100 m", also for apartments
- [x] The page lists each lake and stream with its distance, its size on the plot and its protection
- [x] For water that is not registered as protected, the page says to ask the municipality before a change
- [x] The page says that a small garden pond is often missing on the map
- [x] A stream in a pipe does not count
- [x] The assistant can use it, and the preparation of a viewing names it

Found while building:

- In 6 by 6 km of countryside on Funen, GeoDanmark has 254 lakes, and 108 of them are not in the register of protected nature. The register has 22 lakes that GeoDanmark lacks, so both count.
- In the same place GeoDanmark has 78 km of open streams, against 41 km of protected ones.
- 5% of those lakes are smaller than about 110 m², so most garden ponds are not on the map.
- The two maps draw the same stream up to some metres apart. So a stream is protected when more than half of its line near the plot lies within 10 m of a protected one.
- In a random sample of 150 houses of a real database, on a copy: 0 have water on the plot, 14 have a lake within 100 m, and 17 a stream. All 14 lakes are protected, and 13 of the 17 streams are not.
- A shape that cannot be read raised an error that stopped the look-up. It is now a missing answer, as for the other registers.
