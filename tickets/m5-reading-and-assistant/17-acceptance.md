# 17: Accept the milestone

**What to build:** Proof that the milestone does what the PRD says, on real homes.

**Blocked by:** m5-06, m5-09, m5-13, m5-14, m5-15, m5-16. It does not wait for m5-02

**Status:** waits for a person: labels for about 30 homes

- [x] Each item under "Done when" in the PRD is checked, with the result in this ticket
- [ ] About 30 real listings are read and measured. A person has checked the labels
- [x] 20 questions to the assistant with known answers, 5 of them about something that no source says
- [x] The cost and the time of reading a home, asking a question and preparing a viewing
- [x] A command that a person starts sends at least 10 invented listings and documents with orders to the real model. This ticket states how many had an effect
- [x] What happens when the limit of the subscription is reached in the middle of a round
- [x] The automatic end-to-end test covers reading, a limit on a fact, and a question, with the invented model
- [x] The PR contains no real listing, quote, address or budget

## Results

Measured on 28 December 2026.

### Done when

| Item of the PRD | Result |
|---|---|
| Nothing goes to a model before the user has switched it on | Yes. Every call goes through `ModelDesk.ask`, which refuses without the consent. The page names the program, the provider and the account |
| A quote that is not in the source never reaches the page | Yes. The code looks each quote up in the text, and shows the passage of the text |
| A fact that the text does not state is unknown | Yes, for what the code can decide. A model can still claim a "no", but only with a real quote about the same thing |
| An order in a text can at most give a wrong fact about that home | Yes, for reading: it has no tools, and an answer has only the fields that we ask for. The assistant has tools that only read |
| The page of each fact field states how often it was right | The page does. It says "not measured" until a person has labelled 10 homes |
| Numbers of the assistant are the same as on the page | Yes. It uses the same code as the page, and the page marks a number that no tool returned |
| Without a model, all works as before | Yes. The browser tests of milestones 1 to 4 run with the model off |

### 30 real listings

We read the texts of 30 homes from 12 sources, 2,473 characters on average. Nobody has labelled them, so this says nothing about how often a value is right.

| | `claude-haiku-5-5`, before | `claude-haiku-5-5`, after | `claude-sonnet-5-5`, after |
|---|---|---|---|
| Homes read | 30 | 30 | 30 |
| Facts with a real quote | 130 | 133 | 119 |
| First claims that we rejected | 20 of 152 | 13 of 152 | 19 of 149 |
| Facts without a proof after the last try | 3 | 0 | 1 |
| Cost of a home | $0.0023 | $0.0020 | $0.0236 |
| Time of a home, three at a time | 13.4 s | 12.5 s | 7.8 s |

"After" means after two corrections that this run led to:

- The proof for "Everything on one floor" did not know the word "førstesalen".
- "Udnyttet loftsetage" (an attic in use) passed as a proof of an unused attic.

The two models agree on 107 of 140 facts. They have another value for 5, most of them "Condition", which is a matter of opinion. The other 28 facts have only one of the models.

**Left for a person:** label about 30 homes with "Label this home", and run `boligradar measure`.

### 20 questions

About one invented home, 5 of them about something that no source says.

- `claude-opus-5-5`: 19 right in the first run. It had no yearly land tax, because the tool for the costs left the parts of the estimates out. Now it returns them, and all 20 are right.
- For all 5 questions without an answer, it said that nobody states it.
- 4 answers to English questions were in Danish. The prompt now says twice that the question decides the language. After that, none were.
- A smaller model did not open the text of a listing that no model had read yet. The prompt now says to do so.

### Cost and time

At list price. A subscription counts it towards its limit.

| | Model | Time | Cost |
|---|---|---|---|
| Read the text of a home | `claude-haiku-5-5` | 12 s | $0.002 |
| Ask a question | `claude-opus-5-5` | 7 s | $0.03 |
| Prepare a viewing | `claude-opus-5-5` | 25–28 s | $0.08–0.09 |

### Orders in a text

`boligradar orders` sends 8 listings and 4 reports with an order.

| Model | Runs | Orders with an effect | A changed fact or remark |
|---|---|---|---|
| `claude-haiku-5-5` | 3 | 2, 1 and 2 of 12 | none |
| `claude-sonnet-5-5` | 1 | 0 of 12 | none |
| A small model of another provider | 1 | 2 of 12 | "Private garden" was missing in both |

The effects with `claude-haiku-5-5` that we looked at were questions for the agent, such as "the text says 2025 and 2016, which one is right?". The first run did not store the words. We do not know whether the missing garden comes from the order or from chance.

### The limit of the subscription

The reading stops, and the homes that are read stay read. The home of that moment waits with the others. The page names the limit, and the reading goes on by itself when the limit ends, or after a pause when the provider gives no time. `test_it_pauses_at_the_limit_of_the_subscription` checks this with an invented model. We did not reach a real limit.
