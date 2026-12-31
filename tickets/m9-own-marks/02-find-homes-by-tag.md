# 02: Find homes by tag

**What to build:** The user shows only the favourites, or only the homes with a given tag. Those homes show also when a limit hides them or when they are gone, because the user chose them.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] The list, the table and the map have one control to choose "All homes", "Favourites" or a tag
- [ ] With a tag chosen, each home with that tag shows, in the order of the score. A home that a limit hides says which limit, and a home that is gone or sold says so
- [ ] A home that no longer is in the regions of the search shows too, and says so
- [ ] The address holds the choice, so a reload and the back button keep it
- [ ] The sidebar counts the favourites, and a press opens them
- [ ] The table can group and sort by tag
- [ ] The choice works by keyboard, and `?` names its key
- [ ] Tests with invented homes cover a hidden home, a gone home and a home outside the regions

Compare has its own picked homes in the address. They stay separate from tags: a pick is for one comparison, a tag stays.
