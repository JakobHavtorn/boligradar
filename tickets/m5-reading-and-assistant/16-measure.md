# 16: Measure how often the facts are right

**What to build:** A command compares the facts with labels that a person has checked, and gives the result for each field.

**Blocked by:** m5-04. The photos join when m5-06 is there

**Status:** ready-for-agent

- [ ] A page to label a home: the text and the photos on one side, the fields on the other. The facts of the model are hidden until the label is stored
- [ ] The labels stay in the local database. The repository has only invented ones
- [ ] `boligradar measure` gives counts and not only a share, such as "right in 9 of 11 homes where the text states it, invented in 1". Text and photos are counted apart
- [ ] With fewer than 10 homes that state a fact, it says "too few to tell". 24 right of 30 can mean anything from 63% to 90%
- [ ] It also gives the rate of rejected quotes, and the accuracy of facts that passed only after a retry
- [ ] It compares two models on the same labels, with their time and cost. The result chooses the default model for reading
- [ ] The notice at a hard limit goes away only for a field with at least 10 such homes and at least 90% right
- [ ] The page of each fact field shows its counts, or "not measured"
