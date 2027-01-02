# 12: Fewer notes over the results of a search

**What to build:** Over the map and the table of a search, the page shows a short status in one or two lines. The details stay one hover or click away.

**Blocked by:** m8-17, m8-18

**Status:** done

Today, above the results, the page shows the legend, the time of the last collection, a failed local plan, the coverage of each region (`web/src/Coverage.tsx`), and a warning for each index and postcode (`web/src/CollectionBar.tsx`, from `src/boligradar/app/collecting/read_pages.py`), then the setting of the model. A search of Copenhagen gives about 15 lines, and most say "The site of X has no page for 1 home". They repeat the same fact for each index and each postcode, and the user can do nothing about most of them. The results start below the first screen on a narrow window.

Decided with the user on 2 January 2027, so no prototype round:

- **One line per kind of note, with the details in a fold.**
- **The user must act on** a changed page of a site, a failed local plan, and an incomplete collection. **A missing page of an estate agent and the coverage only inform.**
- **The warnings group by kind and by site,** not by index and postcode. Two indexes that miss the same home count it once.
- **The legend goes into the map, and the setting of the model into the settings of the search.**
- **Why the blockers:** the ticket rewrites the area above the results, whose texts m8-17 moves to `texts()`, and its warnings go out as keys with a kind, a site and the homes, the seam of m8-18.

Then:

- [x] The server sends each warning with a kind, a site and the homes, not as a finished sentence, so that the page can group them
- [x] Above the results, the page shows at most three lines of status, whatever the number of postcodes
- [x] A note that needs the user to act stands out, as the orange line of today does. A note that only informs is quiet
- [x] The details of each note are one click or hover away, work by keyboard, and name the homes
- [x] The same home missing from two indexes counts once
- [x] On a narrow window, the first results show on the first screen
- [x] The browser tests check the short status and open the details
