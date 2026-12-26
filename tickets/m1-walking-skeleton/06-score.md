# 06: Rank homes by wishes

**What to build:** The user adds weighted wishes to a search. The list sorts by score, and shows how far a home could rise when more is known.

**Blocked by:** 03

**Status:** done

- [x] Yes/no, category, number and range wishes work as the spec describes under "Score". `nearest` wishes wait for milestone 4
- [x] `ideal` can be above or below `worst`, and a range wish falls to 0 at half and double by default
- [x] Each field has a group. The user weights the groups and the wishes in them, and only groups with wishes count
- [x] Each person from the settings can rate a home, and the average works as a wish
- [x] An unknown wish counts as 0. The list shows score and best score, with the unknown part hatched
- [x] The user can sort by score or by best score
- [x] Each wish has its own box under its group. Its chart shows the homes and a line for the points, with a handle for each end
- [x] Group and wish weights can be set by keyboard
- [x] The shares of all wishes add up to 1, and a test checks it
- [x] The user can open a score and see the score of each group and the part from each wish
- [x] A home where every wish is unknown has no score and sorts last
- [x] A search without wishes sorts by a field that the user chooses
- [x] A changed weight updates the list without collecting again
