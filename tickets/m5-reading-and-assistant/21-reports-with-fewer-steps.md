# 21: Get reports in with fewer steps

**What to build:** The user asks for the reports of a home with one click, saves the files, and confirms which home they belong to.

**Blocked by:** m5-08, m5-19

**Status:** ready-for-agent, after the review comments on the open PRs of milestones 4 to 6 are handled. The user chose this way on 28 December 2026

Asking:

- [ ] The page of a home has "Get the reports". It opens the page of the agent
- [ ] When the page of the agent states an email address, there is also an email in Danish with the address and the case number of the home. It opens in the user's own mail program. The tool sends nothing

Receiving:

- [ ] The user can choose one folder to watch. It is off until then, and the tool never changes or deletes a file there
- [ ] Code reads page 1 of each new PDF file on this computer. It suggests the home and the kind of report, by address and parcel
- [ ] The user confirms each file before it is added. When nothing fits, the user picks the home or ignores the file. An ignored file is not shown again
- [ ] An apartment and its common property have reports of their own, so the page asks which one it is
- [ ] The report whose period starts last counts, and the page shows the period
- [ ] No file goes to a model by itself. The button "Read" stays, with consent and the daily limit as before
- [ ] Tests use invented reports
- [ ] Somebody has tried one real report of each kind, and written here whether code can read page 1. When it cannot, the user picks the home by hand. No real report enters this repository
