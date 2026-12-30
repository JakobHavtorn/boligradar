# 26: Ask across all searches

**What to build:** A conversation that belongs to no single search, for a question such as "Which homes in all our searches are near a forest and under our budget?"

**Blocked by:** 25

**Status:** done, apart from the trial with real questions. It needs the model and real searches of the household

All searches share one store of homes, so the model can look in all of them. But the budget, the limits, the wishes, the trips and the score belong to one search. One home can be in two searches with two scores.

- [x] "All searches" can be chosen as the subject of a conversation, and its title says so
- [x] A tool lists the searches with their names and the number of their homes. The other tools take the search that they look in
- [x] An answer names the search with each score, cost and trip. A number that depends on a search never stands without its name
- [x] A home that is in several searches counts once, and links to the search that the model looked in
- [x] A conversation about all searches stays when a search is deleted. An answer that rests on the deleted one says that it is old
- [x] The switch for private data counts for all searches, and the page says that
- [ ] A trial with real questions shows how often the model mixes up two searches. The tests hold the kinds of fault that it finds

## How it works

- `About(None)` is the subject, and `/api/questions` its route. Its stored questions have no search, so deleting a search keeps them.
- `AllSearchTools` gives `searches`, and `find_homes`, `listing_texts`, `home` and `household` with a `search` argument. Each home has `search`, `also_in_searches`, and `of_the_search`: the keys whose values the search calculates, such as costs, trips and the score.
- The check of an answer knows the values of each search. A number that one search gives needs the name of that search in the same part, or the part gets the doubt `no_search`. A number of one search beside the name of another one gets it too. The values of a home come from the first search that the model looked in, so a table never mixes two searches.

The tests hold the faults that we expect: a score without its search, a cost of one search beside the name of another one, and a table without its search. The trial can add more.
