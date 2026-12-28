# 01: Collect the three types

**What to build:** The three types in the model, the indexes and the page readers. A listing states the technical price, and whether a plot is for all year.

**Blocked by:** milestone 5

**Status:** ready-for-agent

- [ ] `HomeType` has holiday home, cooperative home and plot. A search that names no type keeps its old types
- [ ] danbolig and home give the homes of each type, and only when a search asks for it
- [ ] A combined type counts as its first part, except that a home with a cooperative part is a cooperative home
- [ ] The readers of all agents read a page of each type that the agent sells. The fee of a cooperative home becomes the owner cost, and the technical price has a field
- [ ] A value of 0 for area, rooms or technical price is a missing value
- [ ] A plot says whether it is for a home all year or for a holiday home
- [ ] A cooperative home needs its floor and door to match, as an apartment does. A plot without a house number is matched by its address as written, and an uncertain match stays apart
- [ ] Farms, allotment gardens and rented homes stay out
