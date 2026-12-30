# 27: Answers in one piece

**What to build:** An answer in the chat box reads like one text, with paragraphs, lists and headings where they help. A mark of doubt stands only where something is in doubt.

**Blocked by:** none

**Status:** done

The question "What information is available to you?" gave eight loose paragraphs, each with the orange line "The model does not say where this is from". There are two causes:

- The schema of an answer is a list of parts, and each part holds one source. So the model writes one paragraph for each source, and cannot make a list or a heading.
- A part without a quote and without a tool gets the doubt `no_basis` (`src/boligradar/extraction/answering.py`). The rule is for facts about a home. It also hits a sentence about the assistant itself, an introduction, and a "no".

Decided on 30 December 2026:

- **Form:** an answer stays a list of parts, because code can then check each statement on its own. Each part now names its form: the start of a paragraph, the next sentence, an item of a list, or a heading. Conversations from before have only paragraphs.
- **Source:** a statement about a home, an area or a cost needs one. The model marks a part about itself with `about_assistant`. Boligradar accepts that only without a number, a home, a table or a comparison.
- **Doubt:** the statement has a wavy line and a small sign, with the reason on hover and focus. Each reason stands once below the answer.
- **Label of a source:** a name, such as "Listing" or "Costs", in place of a number. A press opens the quote and the link.

Limits: in an answer about one home, code cannot see that a part about the assistant speaks of that home without its address. The trial had seven questions in English and Danish, about all homes and about one, and no such part.

Then:

- [x] An answer can have paragraphs, headings and lists, and a list item can have its own source
- [x] A sentence about the assistant or the tool has no mark of doubt. A statement about a home without a source still has one
- [x] An unknown number, a false quote, an unknown home and an unknown photo are found as today
- [x] The same reason of doubt never stands more than once below an answer
- [x] A question about what the assistant can do gets a short answer: a sentence and a list with groups
- [x] Old conversations stay readable
- [x] The copied answer keeps the headings, the lists and the doubts
- [x] A trial with a real model and invented homes has at least five kinds of question, also "What information is available to you?"
