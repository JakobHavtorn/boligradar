# 26: Ask across all searches

**What to build:** A conversation that belongs to no single search, for a question such as "Which homes in all our searches are near a forest and under our budget?"

**Blocked by:** 25

**Status:** ready-for-agent

All searches share one store of homes, so the model can look in all of them. But the budget, the limits, the wishes, the trips and the score belong to one search. One home can be in two searches with two scores.

- [ ] "All searches" can be chosen as the subject of a conversation, and its title says so
- [ ] A tool lists the searches with their names and the number of their homes. The other tools take the search that they look in
- [ ] An answer names the search with each score, cost and trip. A number that depends on a search never stands without its name
- [ ] A home that is in several searches counts once, and links to the search that the model looked in
- [ ] A conversation about all searches stays when a search is deleted. An answer that rests on the deleted one says that it is old
- [ ] The switch for private data counts for all searches, and the page says that
- [ ] A trial with real questions shows how often the model mixes up two searches. The tests hold the kinds of fault that it finds
