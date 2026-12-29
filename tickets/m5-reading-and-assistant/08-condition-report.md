# 08: Read the condition report

**What to build:** The user adds the condition report or the electrical report of a home. The model finds each remark, with its page.

**Blocked by:** m5-04

**Status:** ready-for-agent

- [ ] The user adds a PDF file. It stays in the data folder, and the user can remove it
- [ ] Before the first document, the page says that a report names people and goes to the model provider
- [ ] Code takes the text out of the PDF, with `pypdf`
- [ ] A page without text goes to the model as a picture, if the user agrees. What it reads there names the page, shows its picture and counts as less certain, like a photo
- [ ] Each remark has its place, its grade in the scale of the report, its quote and its page. Both the old grades (K1 to K3, UN) and the present colours work
- [ ] A new red flag, "Serious remarks", holds when a report has a remark of the most serious grade. Without a report it says "not checked"
- [ ] A long document is read in parts. The page says which pages were not read
- [ ] The page says that this is no technical advice
- [ ] A test proves that the call has no tools, that the document is marked as data, and that a remark without a valid quote is rejected
