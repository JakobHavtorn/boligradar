# 22: Read the documents by itself

**What to build:** While the model is on, it reads each document of a home without a press, whether the user added it or the tool fetched it.

**Blocked by:** m5-20, m8-06

**Status:** done

Before this, each document waited for "Let the model read it". The user decided on 29 December 2026 that to switch the model on is enough.

- [x] It reads every kind: condition, electrical and energy label report, local plan, and the papers of the association or the sale
- [x] What the user added comes first and has no limit for a day. `plans_per_day` limits the fetched plans, because a new search can bring hundreds
- [x] It sends the text only. Pictures of pages still need a press, also for a grade that is only a drawn sign
- [x] A reading with pictures is never replaced by one without them
- [x] Homes with the same fetched plan share one reading, when the question is the same. The question has the type of the home and its part of the plan, and leaves out its size and age
- [x] A home whose part of the plan or whose numbers in the register change gets a new reading of the plan
- [x] Nothing goes out while the model is off, or to an account that the user has not allowed
- [x] When the limit of the subscription is reached, it goes on when that limit ends. A document that fails, or that the user stops, does not block the others
- [x] The page says before the user adds a file that the model reads it, and who gets the text. "Model" says it too
