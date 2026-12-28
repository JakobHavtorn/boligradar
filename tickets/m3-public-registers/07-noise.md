# 07: Show noise from roads, railways and airports

**What to build:** The page of a home shows the noise level, and a search can use it.

**Blocked by:** m3-05, for the shared client

**Status:** done

Checked on 28 December 2026: `https://wfs2-miljoegis.mim.dk/stoej/ows` answers without a key, and has 34 layers. They cover large roads, roads in the large cities, railways, metro, airports and industry. Each has the level over a day (Lden) and at night (Lnight), at a height of 1.5 m and of 4 m.

To find out first:

- Which layers are the newest, and which year do they show? One airport layer has "2017" in its name, and one road layer has "test".
- What does the service answer for a home beside a road with known noise? We have tried only a square where the railway layers have nothing, and no road layer.
- Which areas did the mapping cover? The map has only large roads outside the large cities.

Then:

- [x] The level by day and at night for each source, as the interval that the map has
- [x] Three answers: a level, "below the lowest level of the map", and "not mapped here". The last two are never the same
- [x] A search can have a limit or a wish for road noise. A home that is not mapped has an unknown value
- [x] A warning above a level that is set in code, with its source. The spec has 65 dB as its example
- [x] The page shows the year of the map

Found while building:

- The WFS has the levels of 2017 only. The map of 2022 exists as pictures ([WMTS](https://tilecache2-miljoegis.mim.dk/gwc/service/wmts?REQUEST=getcapabilities)) and as a download of 2 GB. The register reads the colours of the pictures. Each colour is one step of 5 dB.
- The colours fit the levels of 2017 at 120 places in Copenhagen: each lies mostly in the same step or in one beside it.
- Railways and roads come from Nord2000 at 1.5 m, which the Danish limits are for. The 2022 map of the airport exists only with the method of the EU, at 4 m.
- The map has all roads in 14 municipalities around Copenhagen, and in the central parts of Aarhus, Odense and Aalborg ([Miljøstyrelsen](https://mst.dk/erhverv/rent-miljoe-og-sikker-forsyning/stoej/kortlaegning-af-stoej)). Elsewhere it has only large roads. For the three cities the register takes a mapped street within 150 m as the sign that all roads are there.
- The level is that of the loudest spot within 10 m, because the map has no level inside a building.
- The limits are 58 dB for roads, 64 dB for railways and 55 dB for airports. The warning starts at the steps of 65, 65 and 55 dB.
- On a copy of a real database, all 107 homes for sale got an answer. 11 are "not mapped here", 36 are below 55 dB, and 20 have a warning about roads.
