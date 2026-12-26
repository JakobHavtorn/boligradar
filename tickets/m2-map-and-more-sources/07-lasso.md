# 07: Draw a region on the map

**What to build:** The user draws a region on the map. It works like a region of postcodes: the tool collects its homes and ranks them.

**Blocked by:** m2-06

**Status:** ready-for-agent

A source can search postcodes and municipalities. A drawn region must therefore become a set of postcodes for collecting, and the drawing then decides which homes are inside.

Verify first: Bifrost's `/search` accepts a polygon and says that it returns every division that touches it. If that gives the postcodes of a drawing, no border data is needed on our side. danbolig also has a `Polygon` filter, but home may not.

- [ ] The user draws with the mouse or a finger, sees the shape, names the region, and can cancel with Escape
- [ ] A search can have drawn regions together with postcodes and municipalities
- [ ] A drawn region can be renamed, drawn again and deleted. The other regions keep their data
- [ ] The tool collects every postcode that the drawing touches. The page says which, and how many homes that adds, before it starts
- [ ] A home belongs to the region when its point is inside the drawing
- [ ] A home without a point cannot be placed. It is flagged as "place unknown", and never silently left out
- [ ] Drawing a new region inside postcodes that are already collected sends no request to an index
- [ ] A drawing that crosses itself is either repaired or refused, with a reason
- [ ] A very large drawing asks the user to confirm, because it means many requests
- [ ] Export and import of a search keep the drawing
- [ ] While a region is drawn, the search editor closes and then returns to the same place
- [ ] Without an address key, the page explains why drawing is not available, and postcodes still work
- [ ] Every other step works by keyboard. For a person who cannot draw, postcodes and municipalities give the same function
