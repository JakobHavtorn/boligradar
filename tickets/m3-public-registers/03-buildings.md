# 03: Show what the building register says

**What to build:** The page of a home shows its registered buildings, and a search can use the new facts.

**Blocked by:** m3-01

**Status:** done

The source is BBR on Datafordeler. The owner reports the facts, so they can be old or wrong.

- [x] For each home: living area, basement, used attic, build year, year of rebuilding, floors, bathrooms, toilets, heating, outer walls, roof material
- [x] Garages, carports and outbuildings, with their areas. They often have no address, so find them through the property or the plot
- [x] Buildings that BBR marks as historical, or as registered by mistake, do not count
- [x] When BBR and the listing differ, the page shows both. The listing stays the value that counts
- [x] A fact that the listing does not state comes from BBR, and the page names BBR as its source. This helps homes whose agent does not state bathrooms or a garage
- [x] A garage in BBR and a garage in the listing are not counted twice
- [x] New fields in the search: basement, heating, roof material
- [x] New warning: a roof that can contain asbestos. BBR has a code for it. A roof whose code does not say so is "not stated", and not "no asbestos"
- [x] An apartment has its own unit in the building. The facts of the whole building are shown as such
- [x] The page shows how much of the plot is built on. It does not say whether the household may extend, because that depends on the local plan

Found while building, on a copy of a real database with 107 homes for sale that a search wants:

- The register has one dwelling for 102 of them. The other 5 have several dwellings at one address, or none, so their facts stay unknown.
- It agrees well with the listings: the living area for 99 of 100, and the build year for 91 of 93.
- It fills the bathrooms of 66 homes, the toilets of 47, a garage or carport of 41, and the build year of 9.
- 15 homes have a roof that can contain asbestos.
- **The floors are not comparable.** Agents count the attic and the basement, and BBR does not. So BBR never fills the floors.
- **BBR has no area for an attic that is not used.** So the search cannot have that field. Milestone 5 can look for it in the text of the listing.
- The codes are on [teknik.bbr.dk](https://teknik.bbr.dk/kodelister).
