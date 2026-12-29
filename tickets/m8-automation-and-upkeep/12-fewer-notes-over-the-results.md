# 12: Fewer notes over the results of a search

**What to build:** Over the map and the table of a search, the page shows a short status in one or two lines. The details stay one hover or click away.

**Blocked by:** none

**Status:** needs-detail

Today, above the results, the page shows the legend, the time of the last collection, a failed local plan, the coverage of each region (`web/src/Coverage.tsx`), and a warning for each index and postcode (`web/src/CollectionBar.tsx`, from `src/boligradar/app/read_pages.py`), then the setting of the model. A search of Copenhagen gives about 15 lines, and most say "The site of X has no page for 1 home". They repeat the same fact for each index and each postcode, and the user can do nothing about most of them. The results start below the first screen on a narrow window.

To decide first, with a prototype (`prototype` skill):

- Which notes need the user to act, and which only inform. Proposed: act on a changed page of a site, a failed local plan, and an incomplete collection; only inform on a missing page of an estate agent and on the coverage.
- Where the details go. Ideas: one summary line, such as "12 homes have no page at their estate agent", with the list on hover or in a fold; a "Status" panel next to "Collect now"; the activity list of m8-08. Recommended: one line per kind of note, with the details in a fold.
- How to group the warnings. Proposed: by kind and by site, not by index and postcode. Two indexes that miss the same home count it once.
- Where the legend and the setting of the model go, for example the legend into the map and the model into the settings of the search.

Then:

- [ ] The server sends each warning with a kind, a site and the homes, not as a finished sentence, so that the page can group them
- [ ] Above the results, the page shows at most three lines of status, whatever the number of postcodes
- [ ] A note that needs the user to act stands out, as the orange line of today does. A note that only informs is quiet
- [ ] The details of each note are one click or hover away, work by keyboard, and name the homes
- [ ] The same home missing from two indexes counts once
- [ ] On a narrow window, the first results show on the first screen
- [ ] The browser tests check the short status and open the details

The texts change, so do this before or together with the language ticket m8-09.
