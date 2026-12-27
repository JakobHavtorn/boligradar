# 07: Draw a region on the map

**What to build:** The user draws a region on the map. It works like a region of postcodes: the tool collects its homes and ranks them.

**Blocked by:** m2-06

**Status:** done

A source can search postcodes and municipalities. A drawn region must therefore become a set of postcodes for collecting, and the drawing then decides which homes are inside.

Verified on 27 December 2026 with a public place: Bifrost's `/search` needs a text to match, so it does not list every postcode in a polygon. `/project` does. We ask it for the postcodes in each of the five administrative regions, with the drawing as a filter. It counts each postcode that the drawing touches, and it refuses a shape that crosses itself. So we keep no border data for this.

- [x] The user draws with the mouse or a finger, sees the shape, names the region, and can cancel with Escape
- [x] A search can have drawn regions together with postcodes and municipalities
- [x] A drawn region can be renamed, drawn again and deleted. The other regions keep their data
- [x] The tool collects every postcode that the drawing touches. Before it starts, the page says which postcodes are new, and how many collected homes are inside. It cannot say how many homes a new postcode adds, because that needs the collection itself
- [x] A home belongs to the region when its point is inside the drawing
- [x] A home without a point cannot be placed. It is flagged as "place unknown", and never silently left out
- [x] Drawing a new region inside postcodes that are already collected sends no request to an index
- [x] A drawing that crosses itself is either repaired or refused, with a reason
- [x] A drawing with more than 10 new postcodes says so, and its button names the number, because it means many requests
- [x] Export and import of a search keep the drawing
- [x] While a region is drawn, the search editor closes and then returns to the same place
- [x] Without an address key, the page explains why drawing is not available, and postcodes still work
- [x] Every other step works by keyboard. For a person who cannot draw, postcodes and municipalities give the same function

Decided while building:

- A line that crosses itself in a small loop, as a hand does where it ends, is repaired. A figure of eight is refused.
- A drawing has at most 300 corners. The page drops corners that lie within 2 pixels of the line.
- The key is needed only to draw. A stored region works without it, because it keeps its postcodes.
- The page now sends the regions with its question for their borders. Before, a changed region could show its old border, because the page asked before the search was stored.
