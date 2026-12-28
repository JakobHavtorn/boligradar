# 10: Ask about a home

**What to build:** A box on the page of a home answers one question from everything we know about it.

**Blocked by:** m5-04

**Status:** done

The rules are those of the specification under "Asking about a home".

- [x] The harness starts a command of Boligradar as a tool server. It opens the database for reading only. The home, the search and the privacy switch are fixed when it starts, and it listens on no network port
- [x] The tools give the home with its fields, registers, facts and trips; the listing text; the cost with another budget; and similar homes. Tickets 06, 08 and 09 each add a tool when they are there
- [x] The tools refuse another home, and they refuse the budget, places, notes and ratings when the switch leaves them out. Tests prove both without a model
- [x] The answer is a list of parts. Each has its text, and its quote or the tool answer that it rests on
- [x] Each part appears when it is complete and checked, and not before. Meanwhile, the page shows which data the model looks up
- [x] Each number equals a value of a tool, after the rounding of the page, or stands in a checked quote or in the question. A part with another number shows a warning. Tests cover "about 20,000", "2.5 million" and a number that the user typed
- [x] "What if we put in 200,000 kr. more?" gives the same number as the page does with that budget
- [x] "The listing does not say" is an answer. The user can add the question to the list for the agent
- [x] The answer shows as plain text. Code makes the links, so that a hostile listing cannot carry data out through one
- [x] The user can stop it
