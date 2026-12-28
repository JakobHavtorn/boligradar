# 07: Review the page of a home

**What to build:** A page of a home that says each thing once, reads well from top to bottom, and keeps its explanations out of the way until the user wants them.

**Blocked by:** nothing

**Status:** ready-for-agent

Each milestone added a section, so the page has grown to about twenty of them. The household finds that it repeats itself, has much text that explains, and does not read well. Two columns can still be the best form.

To find out first:

- Which facts stand on the page more than once? List each fact with every section that shows it. Candidates: build year, areas, rooms, garage, energy label and costs, in the table of fields, the registers, the texts that the model read, the documents and the comparison.
- What does a person look for first, second and third on this page? Order the sections by that, and not by the source of the data.
- Which texts explain how a number came to be, and which ones warn? Only the first kind can hide.
- Is a layout of two columns the best one? Compare it with at least one other in a prototype, also on a narrow window, and let the household choose.

Then:

- [ ] Each fact has one place. When sources disagree, that place shows the values and their sources together
- [ ] The sections have an order that the household has agreed to
- [ ] An explanation is a help text behind a small sign beside its number. It opens on hover, on keyboard focus and on a tap, and Escape closes it
- [ ] What the tool does not know, what it has not checked, and each warning stay in view. They never move into a help text
- [ ] The credits that a source demands stay on the page
- [ ] The map of the address also shows the nearest places from "Places and trips". It shows the places and ways of the trips already, but only when the search has trips. A place in the table and its mark on the map point at each other
- [ ] The map starts close to the home, and one press shows all places
- [ ] The page works by keyboard, and a screen reader gets the help texts too
