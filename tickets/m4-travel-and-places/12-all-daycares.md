# 12: Know all daycares

**What to build:** The nearest daycare is the nearest one, and not only the nearest that a volunteer has drawn.

**Blocked by:** m4-03

**Status:** done

The comparison for ticket 11 found this. A daycare on the lists of two municipalities counts as found when our data has one within 100 metres:

| List | On the list | With the map alone | With the building register (BBR) too |
|---|---|---|---|
| Copenhagen, daycare | 526 | 223 (42%) | 420 (80%) |
| Vejle, daycare | 113 | 51 (45%) | 87 (77%) |

In the whole country, the number goes from 2,374 to 5,398.

- [x] The download of the roads also asks BBR for all buildings for daycare. It takes a few seconds, for the whole country
- [x] A building with no daycare within 100 metres becomes a daycare without a name
- [x] Without a key, the download works as before, and the page of a home says that daycares are missing
- [x] The page credits the register
