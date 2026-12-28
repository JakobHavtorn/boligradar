# 08: Read the condition report

**What to build:** The user adds the condition report or the electrical report of a home. The model finds each remark, with its page.

**Blocked by:** m5-04

**Status:** done

- [x] The user adds a PDF file. It stays in the data folder, and the user can remove it
- [x] Before the first document, the page says that a report names people and goes to the model provider
- [x] Code takes the text out of the PDF, with `pypdfium2`
- [x] A page without text goes to the model as a picture, if the user agrees. What it reads there names the page, shows its picture and counts as less certain, like a photo
- [x] Each remark has its place, its grade in the scale of the report, its quote and its page. Both the old grades (K1 to K3, UN) and the present colours work
- [x] A new red flag, "Serious remarks", holds when a report has a remark of the most serious grade. Without a report it says "not checked"
- [x] A long document is read in parts. The page says which pages were not read
- [x] The page says that this is no technical advice
- [x] A test proves that the call has no tools, that the document is marked as data, and that a remark without a valid quote is rejected

## Notes

- `pypdf` cannot draw a page, and many grades are drawn signs. So `pypdfium2` does both.
- The two reports use the same colours for different things. In the electrical report, red is a risk of fire and yellow is a risk of a shock. Both can be dangerous soon, so both count as most serious. The [handbook](https://erhvervsstyrelsen.dk/vejledning-haandbog-for-autoriserede-elinstallatoervirksomheder-der-udarbejder-elinstallationsrapporter) says so.
- We have not seen a real report of either kind. Milestone acceptance needs one.
