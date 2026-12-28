# 01: Collect the three types

**What to build:** The three types in the model, the indexes and the page readers. A listing states the technical price, and whether a plot is for all year.

**Blocked by:** milestone 5

**Status:** ready-for-agent

- [ ] `HomeType` has holiday home, cooperative home and plot. A search that names no type keeps its old types
- [ ] danbolig and home give the homes of each type, and only when a search asks for it. home marks a plot with `isPlot`, which the reader leaves out now
- [ ] A combined type counts as its first part, except that a home with a cooperative part is a cooperative home
- [ ] The readers read a page of each type at danbolig, home, Nybolig, EDC and LokalBolig. The PRD lists what we saw at the other agents. The fee of a cooperative home becomes the owner cost, and the technical price has a field
- [ ] A value of 0 for area, rooms or technical price is a missing value
- [ ] A plot says whether it is for a home all year or for a holiday home
- [ ] A cooperative home without a floor matches only when the address register knows it as one dwelling
- [ ] A plot without a house number matches by case number only. The text "Grund 4" of its address stays
- [ ] A plot and a building never match
- [ ] Farms, allotment gardens and rented homes stay out
