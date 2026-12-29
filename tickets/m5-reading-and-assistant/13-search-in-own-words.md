# 13: Write a search in own words

**What to build:** The user writes "a quiet house with room for an office, close to a station, and a garden in the sun". Boligradar turns it into limits and wishes.

**Blocked by:** m5-12

**Status:** ready-for-agent

- [ ] The model gets the text, the field registry, and the limits and wishes of the search. It gets no budget, regions, places or trips. It returns limits and wishes in the form of the search file
- [ ] Code checks them as it checks an imported file. What does not pass is not used
- [ ] The page shows each suggestion with the words that it comes from. The user ticks those to add. Nothing changes before that
- [ ] What no field can express stands in a list of its own, such as "charming". The user can turn it into an own question of ticket 12
- [ ] The model does not choose regions, budget, places or trips. It says so when the text names them
- [ ] A must and a wish are kept apart: "at least" and "must" give a limit, and the rest give wishes
- [ ] Danish and English both work
