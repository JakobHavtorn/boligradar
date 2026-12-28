# 10: Measure how often the facts are right

**What to build:** A command compares the facts with labels that a person has checked, and gives the accuracy for each field.

**Blocked by:** m5-04

**Status:** ready-for-agent

- [ ] A page to label a home: the text and the photos on one side, the fields on the other. The facts of the model are hidden until the label is stored
- [ ] The labels stay in the local database. The repository has only invented ones
- [ ] `boligradar measure` gives for each field: right, wrong, missed, and stated without a basis. Text and photos are counted apart
- [ ] It also gives the rate of rejected quotes, and the accuracy of facts that passed only after a retry
- [ ] It compares two models on the same labels, with their time and cost. The result chooses the default model for reading
- [ ] A field that is right in fewer than 80% of the labels cannot hide a home as a hard limit without a notice
- [ ] The page of each fact field shows its measured accuracy, or "not measured"
