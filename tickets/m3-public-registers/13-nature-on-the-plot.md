# 13: Lake, stream and protected nature on the plot

**What to build:** A search can ask for a lake, a stream or protected nature on the plot, as a limit or as a wish. The page of a home shows what is registered, and what it means for the owner.

**Blocked by:** m3-02 for the key, m3-06 for the map service

**Status:** done

The user asked for it on 30 December 2026. Two open sources that Boligradar uses already have the data:

| Source | Gives |
|---|---|
| `MAT_Lodflade` of Matriklen, through Datafordeler | The outline of each parcel |
| `dai:bes_naturtyper` of Danmarks Miljøportal | Lake, bog, meadow, salt meadow, heath and grassland that the law protects (§ 3) |
| `dai:bes_vandloeb` of Danmarks Miljøportal | Protected streams, as lines |

- [x] Three fields: "Lake or pond on the plot", "Stream on the plot" and "Protected nature, of the plot" in percent. Each one can be a limit and a wish
- [x] A fourth field, "Protected nature within 100 m", also for apartments. The user asked for it after the first trial, because nature on the plot is rare
- [x] The page of a home lists the types with their size on the plot, and says that a change needs a permit
- [x] "None registered" never reads as "none"
- [x] A home whose plot the register does not find has an unknown value, and not "no"
- [x] For an apartment or a shared plot the fields do not apply, and the page says that the homes share the land
- [x] The nature of a neighbour does not count
- [x] The assistant can use it, and the preparation of a viewing names it

Found while building:

- The service refuses a long question, such as one with the detailed outline of a castle. So Boligradar asks for the box around each parcel and compares the shapes itself.
- An area counts from 10 m² on the plot, because both maps are drawn by hand and their edges do not fit exactly. A stream counts up to 5 m from the plot, because it is often the border.
- Only entries in force count. About 2% of the nature areas have no status or are proposals.
- Egeskov Castle, a public place, has 2 lakes and 2 streams on its land in the register. A test asks the real services for it.
- On a copy of a real database, 70 homes, with the 25 largest plots: the register found each plot, in 0.6 seconds for each home. None has nature on its plot. 7 of the 25 have some within 100 m. So this is rare in a town, and a limit can hide all homes. In a random sample of 150 homes, 18 have protected nature within 100 m.
