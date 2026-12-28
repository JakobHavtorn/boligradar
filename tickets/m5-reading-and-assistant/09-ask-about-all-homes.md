# 09: Ask about all homes of a search

**What to build:** The same box on the page of a search, for questions such as "which three have the best garden for children, and why?"

**Blocked by:** m5-06

**Status:** ready-for-agent

- [ ] A new tool finds homes by limits, sorts them by a field or the score, and gives at most 30 with the fields that the model asked for
- [ ] The model finds a home by the tool, and never by memory. Each home in an answer is a link to its page, and code checks that it exists in the search
- [ ] A question about a fact that few homes have says how many were read
- [ ] The user can mark the homes of an answer for the comparison
- [ ] The privacy switch and the check of the numbers work as in ticket 06
