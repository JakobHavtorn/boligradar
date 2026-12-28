# 01: Collect the three types

**What to build:** The three types in the model, the indexes and the page readers. A listing states the technical price, and whether a plot is for all year.

**Blocked by:** milestone 5

**Status:** done

- [x] `HomeType` has holiday home, cooperative home and plot. A search that names no type keeps its old types
- [x] danbolig and home give the homes of each type, and only when a search asks for it. home marks a plot with `isPlot`, which the reader leaves out now
- [x] A combined type counts as its first part, except that a home with a cooperative part is a cooperative home
- [x] The readers read a page of each type at danbolig, home, Nybolig, EDC and LokalBolig. The PRD lists what we saw at the other agents. The fee of a cooperative home becomes the owner cost, and the technical price has a field
- [x] A value of 0 for area, rooms or technical price is a missing value
- [x] A plot says whether it is for a home all year or for a holiday home
- [x] A cooperative home without a floor matches only when the address register knows it as one dwelling
- [x] A plot without a house number matches by case number only. The text "Grund 4" of its address stays
- [x] A plot and a building never match
- [x] Farms, allotment gardens and rented homes stay out

## What we found

- The saved pages of the three types at danbolig, home, Nybolig, EDC and LokalBolig give their values. One project page at Nybolig states no rooms and no date, and the page reports both as unreadable.
- The agents on the system of Mindworking have no field for the technical price, and LokalBolig leaves it empty on some pages. Then it stays unknown, and so does the fair price.
- We have not seen a page of these types at Estate, Byens Bolig and RealMæglerne.
- The reader versions stay the same. No home of a new type was stored before, so no page needs a second reading.
- An index can write a plot as "Road" and the other one as "Road, Grund 4". These stay two homes, and the page flags no duplicate.
