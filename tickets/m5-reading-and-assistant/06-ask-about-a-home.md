# 06: Ask about a home

**What to build:** A box on the page of a home answers questions from everything we know about it.

**Blocked by:** m5-05

**Status:** ready-for-agent

The rules are those of the specification under "Asking about a home".

- [ ] The model gets read-only tools from a small server that Boligradar starts for the question: the home with its fields, registers, facts and trips; the listing text; a document by page; the cost with another budget; similar homes
- [ ] The server gives data of this home and this search only. It listens on no network port
- [ ] Every number in an answer comes from a tool or from a quote. Code checks this, and marks a number that it cannot find
- [ ] A quote is checked like that of a fact. A failed one does not show
- [ ] "What if we put in 200,000 kr. more?" gives the same number as the page does with that budget
- [ ] "The listing does not say" is an answer. The user can then add the question to the list for the agent
- [ ] A switch leaves out budget, places, notes and ratings. The tools then refuse them, so this does not depend on the model
- [ ] An answer can be saved as a fact, if it fits a field and passes the check
- [ ] The conversation is stored for each home and search. The user can delete it
- [ ] The answer appears while it is written, and the user can stop it
- [ ] A test holds a listing that orders the model to read other homes or the budget, and the tools do not allow it
