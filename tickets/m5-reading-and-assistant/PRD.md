# Milestone 5: a model that reads, and an assistant

## Goal

Milestones 1 to 4 give solid data. A language model now reads what no register and no field says: the text and the photos of a listing, the condition report and the local plan. The household asks questions in its own words, and gets answers with their evidence.

## What the model does, and what it does not

| Job | The model | Code |
|---|---|---|
| Read a text or a photo | Finds the facts, and quotes the text | Checks that the quote is there, and that it holds the number |
| Answer a question | Chooses which data to look up, and writes the answer | Gives the data and calculates every number |
| Turn a wish into a search | Suggests limits and wishes | Checks them, and shows them before anything changes |

The model never supplies a price, area, build year, distance, travel time or cost. It never overrules a listing field or a register. When they disagree, the page shows both.

## In scope

- One interface to the model, for Claude Code and opencode
- Facts from the text of a listing, each with its quote, as fields for limits, wishes, groups and the table
- Facts from the photos, marked as less certain
- Documents: the condition report, the electrical report and the energy label report that the user adds, and the local plan that Plandata links to
- An assistant that answers questions about one home, and later about all homes of a search
- A search written in own words, turned into limits and wishes
- Help before a viewing: what the listing leaves out, where the sources disagree, and what to ask
- A measured accuracy for each fact

## Ideas that we considered

| Idea | Decision |
|---|---|
| Read the unused attic from the listing text | In, ticket 03. No register states it |
| "May we build an extension or a carport?" from the local plan | In, ticket 05. The answer quotes the plan and names the page. It is no legal advice |
| Find contradictions, such as "new roof" in the text and an old asbestos roof in the register | In, ticket 08 |
| Search in own words | In, ticket 07 |
| Ask across homes, such as "which of these has a garden towards the south and an office?" | In, ticket 09 |
| Write to the agent | In part: the page lists the questions in Danish, and the user copies them. Boligradar sends nothing |
| Learn what the household likes from its ratings | Later. A few ratings say little, and a wrong guess is hard to see |
| Read register data that has no structure | Only the plan documents. All other registers that we use give structured answers |
| Guess the price of a sale | Out. A model cannot support such a number with evidence |
| Judge the area or the neighbours | Out. There is no source to check it against |

## Out of scope

Direct model APIs, a server for use outside the page, sending messages, and condition reports that code downloads.

## Done when

- Nothing goes to a model before the user has switched it on. The page says what goes to whom.
- Each fact shows its evidence. A quote that is not in the source never reaches the page.
- A fact that the text does not state is unknown. It is never "no".
- Text in a listing or a document that gives orders to the model has no effect. A test proves it.
- About 30 real listings have labels, and the page of each fact field states the measured accuracy.
- Numbers in an answer of the assistant are the same as on the page.
- Without a model, everything from milestones 1 to 4 works as before.

## What we tried

Measured on 28 December 2026 with Claude Code 2.1.352 and an invented listing:

| Question of the specification | Answer |
|---|---|
| Does Claude Code accept the nested schema that Pydantic generates? | Yes. The reply is in `structured_output` |
| How do we pass photos? | As base64 in a message, with `--input-format stream-json` and `--output-format stream-json` |
| Can we take away all its tools? | Yes, with `--tools ""`. The user's own instructions, plugins and servers stay out too |
| Can it use only our own tools? | Yes, with `--restricted`, `--strict-mcp-config` and `--allowedTools`. With `--safe-mode` our tools do not work either |
| What does reading one listing cost? | 9 seconds, and 0.002 dollars at list price with Claude Haiku 5.5. With a subscription it counts towards the limit of the subscription |
| Does an order in the listing text work? | It did not. The model reported it as a remark |

One model answered "4 rooms" with 4 bedrooms, and marked it as uncertain. So a real quote does not prove the value, and ticket 10 measures it.

## Privacy

- The text and photos of a listing are public. They go to the model provider that the user chose.
- Budget, places, notes and ratings are private. The assistant gets them only for a question, and a switch leaves them out.
- A condition report names people. The page says so before the user adds one.
- Conversations and facts stay in the local database.

## Order and reasons

- **The interface first,** with the switch and the daily limit, so that no later ticket can spend without them.
- **Text before photos:** text is cheaper, and its evidence can be checked.
- **The assistant after the facts and documents:** it answers from them.
- **Measuring can start as soon as facts exist,** and its result can change the default model.

## Tickets

```mermaid
flowchart LR
    t1["01 Interface to the model"] --> t2["02 Read the text"]
    t2 --> t3["03 Facts as fields"]
    t3 --> t4["04 Photos"]
    t3 --> t5["05 Documents"]
    t1 --> t7["07 Search in own words"]
    t5 --> t6["06 Ask about a home"]
    t6 --> t8["08 Before a viewing"]
    t6 --> t9["09 Ask about all homes"]
    t3 --> t10["10 Measure"]
    t4 --> t10
    t8 --> t11["11 Acceptance"]
    t9 --> t11
    t7 --> t11
    t10 --> t11
```

## What the user must do

1. Switch the model on, and choose it.
2. Check the labels of about 30 listings, for ticket 10. We can suggest them, but a label from a model proves nothing.
3. Add a condition report for a home of interest, for ticket 05.
