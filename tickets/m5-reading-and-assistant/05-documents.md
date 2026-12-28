# 05: Read the condition report and the local plan

**What to build:** The user adds a document to a home, or picks a plan that Plandata links to. The model finds what matters in it, with quotes and page numbers.

**Blocked by:** m5-03

**Status:** ready-for-agent

- [ ] The user adds a PDF file: condition report, electrical report or energy label report. It stays in the data folder, and the user can remove it
- [ ] Before the first document, the page says that a report names people and goes to the model provider
- [ ] The text comes from the PDF by code. A page without text says so, and is not guessed
- [ ] From a condition report: each remark, its place, its grade in the scale of the report, and its page. Both the old grades (K1 to K3, UN) and the present colours work
- [ ] A new red flag, "Serious remarks", holds when a report has a remark of the most serious grade. Without a report it says "not checked"
- [ ] From an energy label report: the proposals, with the price and the saving that the report states
- [ ] From a local plan: how much of the plot may be built on, the number of floors, the height, the use, all-year living, and rules about roofs, fences and carports. Each has a quote and a page
- [ ] A plan is downloaded only when the user asks, from the link that Plandata gives
- [ ] A long document is read in parts, and nothing is left out in silence
- [ ] The page says that this is no legal or technical advice
- [ ] A test holds a document with orders to the model, and they change nothing
