# 27: Answers in one piece

**What to build:** An answer in the chat box reads like one text, with paragraphs, lists and headings where they help. A mark of doubt stands only where something is in doubt.

**Blocked by:** none

**Status:** needs-detail

The question "What information is available to you?" gave eight loose paragraphs, each with the orange line "The model does not say where this is from". There are two causes:

- The schema of an answer is a list of parts, and each part holds one source. So the model writes one paragraph for each source, and cannot make a list or a heading.
- A part without a quote and without a tool gets the doubt `no_basis` (`src/boligradar/extraction/answering.py`). The rule is for facts about a home. It also hits a sentence about the assistant itself, an introduction, and a "no".

To decide first:

- The form of an answer. Proposed: blocks (paragraph, heading, list, table), and each sentence or list item can name its source. The alternative is Markdown with marks for the sources, which is easier for a model to write, and harder to check.
- What needs a source. Proposed: a statement about a home, an area or a cost. The model marks a sentence about itself or about how the tool works as such, and Boligradar checks that it has no number and names no home.
- How a doubt shows. Proposed: a small mark at the sentence, with the reason on hover and focus, and one line below the answer when there are any.

Then:

- [ ] An answer can have paragraphs, headings and lists, and a list item can have its own source
- [ ] A sentence about the assistant or the tool has no mark of doubt. A statement about a home without a source still has one
- [ ] An unknown number, a false quote, an unknown home and an unknown photo are found as today
- [ ] The same reason of doubt never stands more than once below an answer
- [ ] A question about what the assistant can do gets a short answer: a sentence and a list with groups
- [ ] Old conversations stay readable
- [ ] The copied answer keeps the headings, the lists and the doubts
- [ ] A trial with a real model and invented homes has at least five kinds of question, also "What information is available to you?"
