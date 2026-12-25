# 06: Rank homes by wishes

**What to build:** The user adds weighted wishes to a search. The list sorts by score, and shows how far a home could rise when more is known.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] Yes/no, category and number wishes work as the spec describes under "Score"
- [ ] `ideal` can be above or below `worst`
- [ ] An unknown wish counts as 0. The list shows score and best score, with the unknown part hatched
- [ ] The user can sort by score or by best score
- [ ] The weight of a wish can be set by keyboard
- [ ] The user can open a score and see the part from each wish
- [ ] A home where every wish is unknown has no score and sorts last
- [ ] A search without wishes sorts by a field that the user chooses
- [ ] A changed weight updates the list without collecting again
