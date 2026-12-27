# 03: Show what the building register says

**What to build:** The page of a home shows its registered buildings, and a search can use the new facts.

**Blocked by:** m3-01

**Status:** ready-for-agent

The source is BBR on Datafordeler. The owner reports the facts, so they can be old or wrong.

- [ ] For each home: living area, basement, attic that is used and not used, build year, year of rebuilding, floors, bathrooms, toilets, heating, outer walls, roof material
- [ ] Garages, carports and outbuildings, with their areas. They often have no address, so find them through the property or the plot
- [ ] Buildings that BBR marks as historical, or as registered by mistake, do not count
- [ ] When BBR and the listing differ, the page shows both. The listing stays the value that counts
- [ ] A fact that the listing does not state comes from BBR, and the page names BBR as its source. This helps homes whose agent does not state bathrooms or a garage
- [ ] A garage in BBR and a garage in the listing are not counted twice
- [ ] New fields in the search: basement, attic that is not used, heating, roof material
- [ ] New warning: a roof that can contain asbestos. BBR has a code for it. A roof whose code does not say so is "not stated", and not "no asbestos"
- [ ] An apartment has its own unit in the building. The facts of the whole building are shown as such
- [ ] The page shows how much of the plot is built on. It does not say whether the household may extend, because that depends on the local plan
