# 03: Create a search and filter homes

**What to build:** The user creates, edits, copies and deletes searches on the page, and switches between them. A search has regions, home types and hard limits. The list shows the homes that pass.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] A search has one or more named regions, each with postcodes and municipalities
- [ ] The field registry holds every stored field with its type, unit and label, and the limit editor builds its choices from it
- [ ] The registry also holds calculated fields. The first are price per m² and days on market
- [ ] Adding a field to the registry makes it available as a limit without other changes
- [ ] Limits support `=`, `<=`, `>=`, `in` and `not_in`
- [ ] `if_unknown` works as `keep`, `exclude` and `flag`, with `flag` as default, and the list names the unknown fields of a flagged home
- [ ] The search editor closes, and one line sums up the search. A new or copied search opens it
- [ ] The open editor shows the ranked list beside it, and the list updates while the user drags
- [ ] Each limit has its own box, with a chart of the homes, a handle on the chart and the number of hidden homes
- [ ] Every number has a field and a handle. `3000000` and `3.000.000` both work
- [ ] Tab moves through the fields and skips the handles, and focus stays in place when the list updates
- [ ] A changed limit updates the list without collecting again
- [ ] The page shows how many homes each limit rules out
- [ ] A search can be exported to a file and imported again
