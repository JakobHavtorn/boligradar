# 02: Find homes by tag

**What to build:** The user shows only the favourites, or only the homes with a given tag. Those homes show also when a limit hides them or when they are gone, because the user chose them.

**Blocked by:** 01

**Status:** done

- [x] The list, the table and the map have one control to choose "All homes", "Favourites" or a tag
- [x] With a tag chosen, each home with that tag shows, in the order of the score. A home that a limit hides says which limit, and a home that is gone or sold says so
- [x] A home that no longer is in the regions of the search shows too, and says so
- [x] The address holds the choice, so a reload and the back button keep it
- [x] The sidebar counts the favourites, and a press opens them
- [x] The table can group and sort by tag
- [x] The choice works by keyboard, and `?` names its key
- [x] Tests with invented homes cover a hidden home, a gone home and a home outside the regions

Compare has its own picked homes in the address. They stay separate from tags: a pick is for one comparison, a tag stays.

Found while building:

- One control (`MarkChoice`) stands above the homes in `ViewTools`, so the list beside the map and the table share it. The compare view has no mark choice, and choosing a mark leaves the groups behind, so the two never meet in one address.
- The homes of a mark come from `/api/evaluate?tag=…`. A `keep_all` mode beside `matches` and `hidden` evaluates every home with the tag, so the score, the limits and the travel times are those of the search. The order is the sort of the search, which is the score when it has wishes.
- A home that the search does not count gets `outside` on its row: `"regions"` or `"home_type"`. The page says so in its own words, because a tag belongs to the home in all searches.
- The table view had no Sort control, only its column headings. It got the same Sort select as the map view, so sorting by tags works there; "Tags" is a choice beside the scores.
- Sorting and grouping by tag need the tag names on the server. The API passes a mapping (home to tag names) into `search.evaluate` and `search.groups`. Nothing in `search` reads the tag store, so the score still cannot use tags.
- The tag groups in the table have the positional keys of the other groups, like regions, and the homes without any tag form a group of their own.
