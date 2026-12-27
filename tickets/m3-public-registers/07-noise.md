# 07: Show noise from roads, railways and airports

**What to build:** The page of a home shows the noise level, and a search can use it.

**Blocked by:** m3-05, for the shared client

**Status:** ready-for-agent

Checked on 28 December 2026: `https://wfs2-miljoegis.mim.dk/stoej/ows` answers without a key, and has 34 layers. They cover large roads, roads in the large cities, railways, metro, airports and industry. Each has the level over a day (Lden) and at night (Lnight), at a height of 1.5 m and of 4 m.

To find out first:

- Which layers are the newest, and which year do they show? One airport layer has "2017" in its name, and one road layer has "test".
- What does the service answer for a home beside a road with known noise? We have tried only a square where the railway layers have nothing, and no road layer.
- Which areas did the mapping cover? The map has only large roads outside the large cities.

Then:

- [ ] The level by day and at night for each source, as the interval that the map has
- [ ] Three answers: a level, "below the lowest level of the map", and "not mapped here". The last two are never the same
- [ ] A search can have a limit or a wish for road noise. A home that is not mapped has an unknown value
- [ ] A warning above a level that is set in code, with its source. The spec has 65 dB as its example
- [ ] The page shows the year of the map
