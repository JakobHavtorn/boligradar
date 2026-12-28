# 16: Measure how often the facts are right

**What to build:** A command compares the facts with labels that a person has checked, and gives the result for each field.

**Blocked by:** m5-04. The photos join when m5-06 is there

**Status:** built. The choice of the model waits for labels of real homes, which a person must make

- [x] A page to label a home: the text and the photos on one side, the fields on the other. The facts of the model are hidden until the label is stored
- [x] The labels stay in the local database. The repository has only invented ones
- [x] `boligradar measure` gives counts and not only a share, such as "right in 9 of 11 homes where the text states it, invented in 1". Text and photos are counted apart
- [x] With fewer than 10 homes that state a fact, it says "too few to tell". 24 right of 30 can mean anything from 63% to 90%
- [x] It also gives the rate of rejected quotes, and the accuracy of facts that passed only after a retry
- [ ] It compares two models on the same labels, with their time and cost. The result chooses the default model for reading
- [x] The notice at a hard limit goes away only for a field with at least 10 such homes and at least 90% right
- [x] The page of each fact field shows its counts, or "not measured"

## Notes

- "At least 90% right" counts an invented value as wrong. An invented value hides a home as easily as a wrong one.
- `boligradar measure --model A --model B` asks each model only about labels that it has not seen. The answers go to no home.
- Two models read 10 invented homes. `claude-haiku-5-5` took 7.0 s and $0.0012 for each text, and `claude-sonnet-5-5` 5.1 s and $0.0153. Both gave the same 57 facts, each with a real quote. The labels came from a script that knew 38 of them. This shows that the command works, and says nothing about real homes.
- To choose the default model, label about 30 real homes, and run the command with both names.
