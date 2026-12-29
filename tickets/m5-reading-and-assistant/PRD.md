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
- Own questions of the household, asked of every home
- Help before a viewing: what the listing leaves out, where the sources disagree, and what to ask
- A measured accuracy for each fact

## Ideas that we considered

| Idea | Decision |
|---|---|
| Read the unused attic from the listing text | In, ticket 04. No register states it |
| "May we build an extension or a carport?" from the local plan | In. Plandata has the share, the floors and the height for about half of the plans, as data (ticket 07). The model reads the rest, with a quote and a page (ticket 09) |
| Find contradictions, such as "new roof" in the text and an old asbestos roof in the register | In, ticket 14 |
| Search in own words | In, ticket 13 |
| Ask across homes, such as "which of these has a garden towards the south and an office?" | In, ticket 15 |
| The same own question for every home, such as "is there room for a cargo bike?" | In, ticket 12. The answer becomes a field |
| Papers of an association: shared debt, planned works, rules | In, ticket 09. A listing rarely states the debt |
| Show what an agent changed in the text, such as a removed "new roof" | In, ticket 03. Code finds it |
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
- An order in a listing or a document can at most give a wrong fact about that home. It cannot reach other data, and it cannot send anything.
- About 30 real listings have labels, and the page of each fact field states how often it was right.
- Numbers in an answer of the assistant are the same as on the page.
- Without a model, everything from milestones 1 to 4 works as before.

## What we tried

Measured on 28 December 2026 with Claude Code 2.1.352 and an invented listing:

| Question of the specification | Answer |
|---|---|
| Does Claude Code accept the nested schema that Pydantic generates? | Yes. The reply is in `structured_output` |
| How do we pass photos? | As base64 in a message, with `--input-format stream-json` and `--output-format stream-json` |
| Can we take away all its tools? | Yes, with `--tools ""`. The user's own instructions, plugins and servers stay out too. The email address of the account does reach the model |
| Can it use only our own tools? | Yes, with `--restricted`, `--strict-mcp-config` and `--allowedTools`. With `--safe-mode` our tools do not work either |
| What does reading one listing cost? | 9 seconds, and 0.002 dollars at list price with Claude Haiku 5.5. This is a lower bound: the invented listing had 3 sentences. With a subscription it counts towards the limit of the subscription |
| Does an order in the listing text work? | Not in one try. That proves little, so no rule rests on it |
| Do a schema and our own tools work together? | Yes. So an answer can come in parts, each with its quote |

One model answered "4 rooms" with 4 bedrooms, and marked it as uncertain. So a real quote does not prove the value, and ticket 16 measures it.

## Privacy

- The text and photos of a listing are public. They go to the provider and the account that the user chose. The page names both, because a computer can have an account of an employer too.
- Budget, places, notes and ratings are private. The assistant gets them only for a question, and a switch leaves them out.
- A condition report names people. The page says so before the user adds one, and says that the model reads it by itself while it is on.
- Conversations and facts stay in the local database.

## Order and reasons

- **The interface first,** with the switch and the account, so that no later ticket can send data without them.
- **Text before photos:** text is cheaper, and its evidence can be checked.
- **The assistant early:** fields, registers and costs are there already. Photos and documents add their own tool later.
- **The plan register before the plan document:** the register has many of the numbers, and needs no model.
- **Measuring can start as soon as facts exist,** and its result can change the default model.

## Tickets

```mermaid
flowchart LR
    t1["01 Interface"] --> t2["02 opencode"]
    t1 --> t3["03 Read the text"] --> t4["04 Facts as fields"]
    t4 --> t5["05 Read by itself"] --> t12["12 Own questions"] --> t13["13 Search in own words"]
    t4 --> t6["06 Photos"]
    t4 --> t8["08 Condition report"] --> t9["09 Other documents"]
    t7["07 Numbers of the plan"] --> t9
    t4 --> t10["10 Ask about a home"] --> t11["11 Conversations"] --> t15["15 Ask about all homes"]
    t10 --> t14["14 Before a viewing"]
    t4 --> t16["16 Measure"]
    t6 & t9 & t13 & t14 & t15 & t16 --> t17["17 Acceptance"]
    t18["18 Get local plans"] --> t20["20 Fetch local plans"]
    t9 --> t20
    t20 --> t22["22 Read documents by itself"]
    t10 --> t23["23 A question can look at the photos"]
    t6 --> t23
    t6 --> t24["24 More facts from the photos"]
    t10 --> t25["25 A chat box on each page"] --> t26["26 Ask across all searches"]
    t25 --> t27["27 Answers in one piece"]
    t19["19 Get condition reports"] --> t21["21 Reports with fewer steps"]
    t8 --> t21
```

18 and 19 are investigations. Acceptance does not wait for 18 to 22.

## What the user must do

1. Switch the model on, and choose it and its account.
2. Check the labels of about 30 listings, for ticket 16. We can suggest them, but a label from a model proves nothing.
3. Add a condition report for a home of interest, for ticket 08.
